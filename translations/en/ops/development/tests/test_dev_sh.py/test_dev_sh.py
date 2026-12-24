"""`dev.sh` Its structure is invariant.

This is a shell Script，It's impossible to perform unit testing in the same way as with modules；However, the consequences of its mistake were severe（The entire local stack is not starting，
Moreover, error messages often point to different issues）。 So, how many rules should we follow?**You can look up information by simply reading the text**of：

- Cannot be API key Write into the script（It will be submitted）
- Must nohup（No nohup In this case, the process will follow the conversation，This is precisely the problem we need to solve）
- You must stop before starting（The most difficult failure to diagnose is caused by port being in use）
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "dev.sh"


@pytest.fixture(scope="module")
def source() -> str:
    assert SCRIPT.is_file(), f"Not found {SCRIPT}"
    return SCRIPT.read_text(encoding="utf-8")


def test_the_api_key_is_read_at_runtime_not_baked_in(source: str) -> None:
    """key Must be gitignored of runtime-config.local.js Read here.

    Writing it directly in the script is equivalent to submitting the credentials —— This script is for entering the warehouse.
    """
    assert "runtime-config.local.js" in source
    assert "grep -oE 'xApiKey" in source
    # Anything that looks real key These things shouldn't be appearing.
    import re

    assert not re.search(r"sk-[A-Za-z0-9]{16}", source), "The script contains elements that appear to be real key"


def test_processes_are_detached(source: str) -> None:
    """No nohup In this case, the process follows the terminal session —— That's precisely the problem this script is designed to solve.

    Proven through testing：After the conversation, the local stack failed four times，Wait one minute each time you restart cargo。
    """
    assert source.count("nohup ") >= 2, "Both processes need to nohup"
    assert "disown" in source


def test_background_jobs_get_their_own_process_group(source: str) -> None:
    """`nohup` Only blocks SIGHUP，Unstoppable for the entire process group SIGTERM。

    Actual test：Only nohup + disown Time，The calling function will also take the stack with it ——
    The log contains: "received signal 15"，The superficial appearance is that "we've finally been able to talk about it."，"It was gone in an instant."
    `set -m` Make background tasks run in your own process group.
    """
    assert "set -m" in source, "Not opened job control，The background process will die along with the caller"


def test_up_stops_first(source: str) -> None:
    """The port is in use and cannot be released，However, the "cannot start" error often points to a different cause.

    I have had one：Another checkout of jobsd Remaining 41002，The manifestation is 502/503 Storm.
    """
    up = source[source.index("cmd_up()") : source.index("cmd_status()")]
    assert "cmd_down" in up, "up No, it wasn't stopped first"


def test_it_binds_all_interfaces(source: str) -> None:
    """Product-Driven：Development service binding 0.0.0.0，Not to be changed 127.0.0.1。

    Static services are hardcoded cmd_up Inside；The backend address is `api_host` Confirmed，Please see the following real examples bash of.
    """
    up = source[source.index("cmd_up() {") : source.index("cmd_status() {")]
    assert up.count("--host 0.0.0.0") == 1, "Static services should be bound to 0.0.0.0"


def test_failure_shows_the_log_instead_of_just_timing_out(source: str) -> None:
    """The most useless output when a program fails to start is "timeout." You need to get the logs."""
    up = source[source.index("cmd_up()") : source.index("cmd_status()")]
    assert up.count("tail -n") >= 2, "Log entries should be created for both the exit and timeout paths"


def test_the_readme_documents_both_commands(source: str) -> None:
    """If you can't remember it, it's as good as not having it. Both commands must be ops/README.md Inside."""
    readme = (SCRIPT.parents[1] / "README.md").read_text(encoding="utf-8")
    assert "dev.sh up" in readme
    assert "npm run verify" in readme
    # The table titled "Which order covers which" was the focus of this discussion，Must not be lost.
    assert "Reconstruction bundle" in readme


# ---------------------------------------------------------------- Run it through completely bash


def _argv(*extra: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    """Running `dev.sh argv`，It only assembles parameters,Do not touch any ports or start any processes."""
    import os

    run_env = {k: v for k, v in os.environ.items() if k not in ("RUST_API_KEYS", "API_HOST")}
    run_env.update(env or {})
    return subprocess.run(
        ["bash", str(SCRIPT), "argv", *extra],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
        env=run_env,
    )


def _host(done: subprocess.CompletedProcess[str]) -> str:
    assert done.returncode == 0, done.stderr
    args = done.stdout.split()
    return args[args.index("--host") + 1]


def test_the_backend_binds_all_interfaces_with_a_real_key() -> None:
    """key Not when it's the default value，The backend implementation follows the established procedures 0.0.0.0。"""
    assert _host(_argv(env={"RUST_API_KEYS": "some-real-key"})) == "0.0.0.0"


def test_the_backend_falls_back_to_loopback_with_the_default_key() -> None:
    """key Or, the default setting dev-local-key（Or, perhaps not key）Time，dev_stack.py Refuse to listen on non-native addresses，
    Tie 0.0.0.0 of `up` It's impossible to get up. At this point, we should withdraw 127.0.0.1。

    Cause（2026-10-22）：Local key This is the default value，`dev.sh up` Report "a non-default RUST_API_KEYS
    value is required for non-loopback listening" Exit.
    """
    assert _host(_argv(env={"RUST_API_KEYS": "dev-local-key"})) == "127.0.0.1"
    assert _host(_argv(env={"RUST_API_KEYS": "other,dev-local-key"})) == "127.0.0.1"
    assert _host(_argv()) == "127.0.0.1"


def test_an_explicit_host_wins() -> None:
    """`up --host <Address>` Defined API_HOST Override automatic selection."""
    assert _host(_argv(env={"RUST_API_KEYS": "some-real-key", "API_HOST": "127.0.0.1"})) == "127.0.0.1"


def test_dev_sh_and_dev_stack_agree_on_the_default_key(source: str) -> None:
    """The default on both sides key The writing style should be consistent，Otherwise, the judgment of returning to the original machine will be ineffective."""
    import re

    stack = (SCRIPT.parent / "dev_stack.py").read_text(encoding="utf-8")
    stack_default = re.search(r'^DEFAULT_API_KEY = "([^"]+)"', stack, re.M).group(1)
    assert f'DEFAULT_API_KEY="{stack_default}"' in source


def test_up_accepts_host_option(source: str) -> None:
    up = source[source.index("cmd_up() {") : source.index("cmd_status() {")]
    assert "--host)" in up and "--host=*)" in up


def test_the_backend_argv_assembles_under_the_system_bash() -> None:
    """**This is a real runner bash,This is not about reading text.**

    Cause:`dev.sh up`（Without --fast,In other words, it has been modified Rust The path that must be taken next）It has always been bad.
    macOS Self-contained bash 3.2,`set -u` Expand below**Empty array**Register `unbound variable`,And
    `--fast` The condition that an array is not empty, but still functions correctly —— Consequently, I only failed when it was most needed.

    The access control system doesn't prevent someone from reading the text:`"${build_flag[@]}"` It appears to be completely normal. It only malfunctions when...
    bash It only turns red after running for a while.
    """
    done = _argv()
    assert done.returncode == 0, f"Without --fast The parameter assembly failed:\n{done.stderr}"
    args = done.stdout.split()
    assert "--no-build" not in args, "Without --fast However, it skipped the construction phase —— Modified Rust Not re-edited"
    for flag in ("--host", "--port", "--data-root", "--no-sync"):
        assert flag in args, f"Missing {flag}"

    fast = _argv("--fast")
    assert fast.returncode == 0, fast.stderr
    assert "--no-build" in fast.stdout.split(), "--fast Did not skip the build process"


def test_up_actually_uses_the_function_that_is_guarded(source: str) -> None:
    """The access control system is responsible for `stack_argv`,Therefore `cmd_up` We really have to go.

    The cave discovered during the refutation:Inline the parameters cmd_up,The one above is still green —— It's a useless tool
    Function. The actual path does not pass through the code being protected,It's like not having any security at all.
    """
    up_block = source[source.index("cmd_up() {") : source.index("cmd_status() {")]
    assert "stack_argv" in up_block, "cmd_up No more stack_argv,The access control system is no longer recognizing the actual path"
    assert "--data-root" not in up_block, "The parameters have been inline-returned cmd_up completed"


def test_same_origin_is_an_option_of_up_not_a_second_launcher(source: str) -> None:
    """Regarding cross-origin forwarding, the following is the case: `up` Inside,No longer maintain the second startup script separately.

    It goes around WSL2 of localhost Forwarding disabled on port(40001 Through,41000 Unable to),Belongs to
    Detour in specific environments,Therefore, it must be**Options**Not the default;The default setting remains unchanged serve_static。
    """
    up_block = source[source.index("cmd_up() {") : source.index("cmd_status() {")]
    assert "serve_same_origin.py" in up_block, "The "same origin" option has not been implemented on the static service"
    assert "serve_static.py" in up_block, "The default path has been changed —— "Same origin" should be an option"
    assert "--api-base" in up_block, "When the same origin was established, I didn't tell the backend agent where it was"


def test_the_system_bash_is_the_one_that_has_this_trap() -> None:
    """"Why did you say that?" – I want it permanently etched in my mind,Instead of just leaving a single comment.

    bash 3.2 Down `set -u` + Expanding an empty array will fail,4.4+ It's over now. Someday macOS Changed
    Default bash,The one above is still green,However, this will turn red —— At that time, you could delete both of them together,Not instead
    Let a rule that no one remembers the reason for remain in the archives.
    """
    probe = subprocess.run(
        ["bash", "-c", 'set -u; arr=(); printf "%s" "${arr[@]}"'],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if probe.returncode == 0:
        pytest.skip("This system bash It will no longer crash on an empty array,The door access above is for retirees")
    assert "unbound" in probe.stderr.lower()


def test_no_bare_variable_runs_into_non_ascii_text(source: str) -> None:
    """`$VAR，` This style of writing is macOS Built-in bash 3.2 It will explode.

    Cause（2026-10-22）：`echo "… $DEFAULT_API_KEY，The backend only listens to …"` In UTF-8 In the environment
    bash 3.2 Treat as a variable `DEFAULT_API_KEY\\xef…`，Add `set -u` Direct billing unbound variable，
    `dev.sh up` Without `--host` I can't seem to get it right. When variables are followed by Chinese punctuation or characters, they should always be written as `${VAR}`。
    """
    import re

    bad = [
        f"{n}: {line.strip()}"
        for n, line in enumerate(source.splitlines(), 1)
        if re.search(r"\$[A-Za-z_][A-Za-z0-9_]*[^\x00-\x7f]", line)
    ]
    assert not bad, "The variable is immediately followed by a non- ASCII Character，To write ${VAR}：\n" + "\n".join(bad)


def test_the_system_bash_misreads_a_variable_followed_by_cjk_punctuation() -> None:
    """Secure the cause of the previous one：System bash In UTF-8 Yes, it will definitely be mispronounced like that.

    What happens when the system... bash That's not going to happen anymore，This will skip over，The one above can retire together.
    """
    import os

    env = dict(os.environ, LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8")
    probe = subprocess.run(
        ["/bin/bash", "-c", 'set -u; X=1; echo "$X，"'],
        capture_output=True,
        timeout=30,
        check=False,
        env=env,
    )
    # The variable names in the error message contain a half-word UTF-8 Character，Looking at it byte by byte，Do not decode using the text method.
    if probe.returncode == 0:
        pytest.skip("This system bash Do not include Chinese punctuation in variable names")
    assert b"unbound" in probe.stderr.lower()


def test_the_backend_gets_time_for_a_database_upgrade() -> None:
    """When upgrading the library structure, the backend should first compress and back up the entire library，1.4GB Need 1 For several minutes（2026-11-20）。 Previously dev_stack Just waiting 60 Second，The upgrade attempt was deemed a failure and was halted."""
    def timeout(env: dict[str, str] | None = None) -> str:
        done = _argv(env=env)
        assert done.returncode == 0, done.stderr
        args = done.stdout.split()
        return args[args.index("--readiness-timeout") + 1]

    assert float(timeout()) >= 300
    assert timeout({"DEV_STACK_READINESS_TIMEOUT": "900"}) == "900"
