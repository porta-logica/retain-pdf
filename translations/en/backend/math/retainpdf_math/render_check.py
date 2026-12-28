"""Can the formula be included in the layout? PDF：Pass the same set of data to the typesetting engine MathJax（rpr The engine bin/rpr-math-check.js）Test rendering.

Why ask the engine instead of making the decision myself?："It appears to be legal" LaTeX"Having a renderer and being able to 'render' are two different things. Here are some real-world examples."（A textbook on quantum chemistry
Textbook）：`\\rho_{s}(\\mathbf{r}})` One more `}`；`\\mathrm{H_aC_aH_b}` It is legal TeX，But MathJax I used to read it as having double subscripts.
Only if the same renderer is used and the same rewriting process is applied，"ok」equals「PDF "The display shows the contents within."

The engine is Node Program：Let's start a persistent child process here（One per line JSON），Locking and sending/receiving, result caching. Not found node、Engine not installed dependencies
The child process crashed or timed out，Only record the warning once and disable this check——It is icing on the cake，Under no circumstances should the translation fail.
RETAIN_MATH_RENDER_CHECK=0 Close.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import atexit
import json
import logging
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading

from retainpdf_math.render_prep import prepare_formula_for_render
from retainpdf_math.spans import compact_tex
from retainpdf_math.spans import formula_spans

LOGGER = logging.getLogger(__name__)

ENABLE_ENV_VAR = "RETAIN_MATH_RENDER_CHECK"
ENGINE_DIR_ENV_VAR = "RETAIN_RPR_ENGINE_DIR"  # And the assembly line rpr The engine uses the same variable
NODE_ENV_VAR = "RETAINPDF_NODE_BIN"  # Desktop-oriented Electron 本体（Accessories ELECTRON_RUN_AS_NODE=1）
CHECK_SCRIPT = Path("engine") / "bin" / "rpr-math-check.js"
RUNTIME_PACKAGES = ("mathjax-full",)
_REPO_ENGINE_DIR = Path(__file__).resolve().parents[2] / "rendering-engine"
READY_TIMEOUT_S = 30.0
REPLY_TIMEOUT_S = 20.0
CACHE_LIMIT = 20000


@dataclass(frozen=True)
class RenderResult:
    tex: str
    ok: bool
    error: str = ""


class RenderCheckUnavailable(RuntimeError):
    pass


def resolve_engine_dir() -> Path:
    configured = os.environ.get(ENGINE_DIR_ENV_VAR, "").strip()
    return Path(configured).expanduser() if configured else _REPO_ENGINE_DIR


def default_command() -> tuple[list[str], dict[str, str]]:
    """Commands and environment for starting the check service；Throw away what's missing RenderCheckUnavailable（Explain what is missing）."""
    engine_dir = resolve_engine_dir()
    script = engine_dir / CHECK_SCRIPT
    if not script.is_file():
        raise RenderCheckUnavailable(f"Unable to find formula verification service {script}")
    missing = [name for name in RUNTIME_PACKAGES if not (engine_dir / "node_modules" / name / "package.json").is_file()]
    if missing:
        raise RenderCheckUnavailable(f"The engine requires runtime dependencies {', '.join(missing)}：In {engine_dir} Run now npm ci --omit=dev")
    env = dict(os.environ)
    configured = os.environ.get(NODE_ENV_VAR, "").strip()
    if configured:
        if not Path(configured).is_file():
            raise RenderCheckUnavailable(f"{NODE_ENV_VAR} The specified file does not exist：{configured}")
        env.setdefault("ELECTRON_RUN_AS_NODE", "1")
        node = configured
    else:
        node = shutil.which("node") or ""
        if not node:
            raise RenderCheckUnavailable("Not found node")
    return [node, str(script)], env


class FormulaRenderChecker:
    """A persistent check service subprocess. Thread-safe；Not available check() Return None."""

    def __init__(self, command: list[str] | None = None, env: dict[str, str] | None = None) -> None:
        self._command = command
        self._env = env
        self._lock = threading.Lock()
        self._process: subprocess.Popen | None = None
        self._lines: queue.Queue = queue.Queue()
        self._next_id = 0
        self._cache: OrderedDict[tuple[str, bool], RenderResult] = OrderedDict()
        self._disabled_reason = ""

    @property
    def disabled_reason(self) -> str:
        return self._disabled_reason

    def check(self, formulas: list[tuple[str, bool]]) -> list[RenderResult] | None:
        """[(tex, display)] → The result of each formula（Corresponding to the order）；What to do when the service is unavailable None."""
        if os.environ.get(ENABLE_ENV_VAR, "").strip() == "0":
            return None
        with self._lock:
            if self._disabled_reason:
                return None
            pending = [key for key in dict.fromkeys(formulas) if key not in self._cache]
            if pending:
                try:
                    self._ensure_started()
                    self._ask(pending)
                except Exception as exc:  # noqa: BLE001 - Checking functionality is not required and will not affect the translation
                    self._disable(str(exc) or exc.__class__.__name__)
                    return None
            results = []
            for key in formulas:
                result = self._cache[key]
                self._cache.move_to_end(key)
                results.append(result)
            while len(self._cache) > CACHE_LIMIT:
                self._cache.popitem(last=False)
            return results

    def close(self) -> None:
        with self._lock:
            self._stop()

    # ---------------------------------------------------------------- Internal

    def _ensure_started(self) -> None:
        if self._process is not None and self._process.poll() is None:
            return
        command, env = (self._command, self._env) if self._command else default_command()
        self._process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env=env,
        )
        self._lines = queue.Queue()
        threading.Thread(target=self._pump, args=(self._process, self._lines), daemon=True).start()
        ready = self._next_line(READY_TIMEOUT_S)
        if not ready.get("ready"):
            raise RenderCheckUnavailable(f"The service check failed：{ready}")

    @staticmethod
    def _pump(process: subprocess.Popen, lines: queue.Queue) -> None:
        assert process.stdout is not None
        for line in process.stdout:
            lines.put(line)
        lines.put(None)  # Child process exiting

    def _next_line(self, timeout: float) -> dict:
        try:
            line = self._lines.get(timeout=timeout)
        except queue.Empty as exc:
            raise RenderCheckUnavailable(f"Service Check {timeout:.0f}s No response") from exc
        if line is None:
            raise RenderCheckUnavailable("Check service unexpectedly exited")
        return json.loads(line)

    def _ask(self, pending: list[tuple[str, bool]]) -> None:
        assert self._process is not None and self._process.stdin is not None
        ids = []
        for tex, display in pending:
            self._next_id += 1
            ids.append(self._next_id)
            self._process.stdin.write(json.dumps({"id": self._next_id, "tex": tex, "display": display}) + "\n")
        self._process.stdin.flush()
        for request_id, (tex, display) in zip(ids, pending):
            reply = self._next_line(REPLY_TIMEOUT_S)
            if reply.get("id") != request_id:
                raise RenderCheckUnavailable(f"Response to misaligned check service：Looking forward to {request_id}，Received {reply.get('id')}")
            self._cache[(tex, display)] = RenderResult(tex=tex, ok=bool(reply.get("ok")), error=str(reply.get("error") or ""))

    def _disable(self, reason: str) -> None:
        self._disabled_reason = reason
        LOGGER.warning("Formula rendering check has been disabled：%s", reason)
        self._stop()

    def _stop(self) -> None:
        process, self._process = self._process, None
        if process is None:
            return
        try:
            if process.stdin:
                process.stdin.close()
            process.wait(timeout=2)
        except Exception:  # noqa: BLE001
            process.kill()


_SHARED: FormulaRenderChecker | None = None
_SHARED_LOCK = threading.Lock()


def shared_checker() -> FormulaRenderChecker:
    """The process uses a single shared check service（The translation is multi-threaded，Starting a child process is enough）."""
    global _SHARED
    with _SHARED_LOCK:
        if _SHARED is None:
            _SHARED = FormulaRenderChecker()
            atexit.register(_SHARED.close)
        return _SHARED


def unrenderable_formulas(
    source_text: str,
    translated_text: str,
    *,
    checker: FormulaRenderChecker | None = None,
) -> list[RenderResult] | None:
    """The formulas in the translation are incorrect and not from the original text；What to do when the service is unavailable None（The calling party interprets it as "not searched"）.

    First, rewrite it based on the rendered appearance（render_prep：OCR Repair`\\AA` → `Å`……），The formula being checked is the one that is actually passed to the renderer.
    The original text uses the exact same phrasing, and I can't replicate that style，Calculate OCR Or issues related to the renderer，Don't blame the model——Otherwise, even retrying won't fix it.
    Returned tex This is the original text, as written by the model，error This is an error from the renderer.
    """

    def prepared(text: str) -> dict[tuple[str, bool], tuple[str, bool]]:
        out = {}
        for tex, display in dict.fromkeys(formula_spans(text)):
            rendered, still_math = prepare_formula_for_render(tex, display=display)
            if still_math:  # Rewritten in plain text（® such as）Don't ask the renderer
                out[(tex, display)] = (rendered, display)
        return out

    translated = prepared(translated_text)
    if not translated:
        return []
    source = prepared(source_text)
    keys = list(dict.fromkeys([*translated.values(), *source.values()]))
    results = (checker or shared_checker()).check(keys)
    if results is None:
        return None
    by_key = dict(zip(keys, results))
    source_broken = {compact_tex(key[0]) for key in source.values() if not by_key[key].ok}
    return [
        RenderResult(tex=original, ok=False, error=by_key[key].error)
        for (original, _display), key in translated.items()
        if not by_key[key].ok and compact_tex(key[0]) not in source_broken
    ]


__all__ = [
    "ENABLE_ENV_VAR",
    "FormulaRenderChecker",
    "RenderCheckUnavailable",
    "RenderResult",
    "default_command",
    "resolve_engine_dir",
    "shared_checker",
    "unrenderable_formulas",
]
