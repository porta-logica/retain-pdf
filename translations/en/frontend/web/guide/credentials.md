> English translation of [frontend/web/guide/credentials.md](../../../../../frontend/web/guide/credentials.md). The Chinese original is authoritative.

# API Settings: Enter OCR and Translation Keys

![API Settings](../../../../../frontend/web/guide/images/credentials/settings-api.jpg)

At the bottom, click ![Settings](../../../../../frontend/web/guide/icons/settings.svg) → **API Settings**. You need to enter keys for two services, and the costs are based on usage by the respective providers:

1. **OCR Recognition**: Choose a provider and enter its Token. Click "Test".
2. **Translation API**: Choose a provider and enter its API Key. Click "Test API".
3. Click **Save API Settings**.

| What if I don't know which one to choose? | Recommendation |
|---|---|
| Just want to create an account | Choose **GLM-OCR** for OCR and **Zhipu AI** for translation, using the same Zhipu AI key. |
| Want to use different services | Choose **PaddleOCR** for OCR and **DeepSeek** or **Qwen** for translation. |

Each card has a "Get Token/Key" link that takes you directly to the application page. Desktop version keys are only stored on this computer.

<details>
<summary>Detailed Explanation</summary>

RetainPDF itself is free, but translating a book requires two external services, and the costs are based on usage by each provider:

- **OCR Recognition**: Identifies the text, formulas, tables, and image locations on each page of the PDF.
- **Translation API**: Uses a large language model to translate the recognized text into Chinese.

You need to enter the keys for both services in **Settings → API Settings**. This page will automatically appear when you first open the software. To change the settings later, click the gear icon in the bottom bar.

Keys for the desktop version are only stored on your computer, while keys for the Docker web version are stored on the server where it is installed.

## Recommended Combinations

If you're unsure which service to choose, you can start with one of the following:

- **Using a single account**: Choose **GLM-OCR** for OCR and **Zhipu AI** for translation. You can use the same Zhipu AI API key for both services, and you don't need to enter anything in the OCR field.
- **Using separate accounts**: Choose **PaddleOCR** (Baidu PaddlePaddle) for OCR and **DeepSeek** or **Qwen** (Alibaba Cloud Tongyi Diannv) for translation.

You can change the services at any time, but this will only affect future tasks.

## OCR Recognition

Choose one of the three services, select the card, and then enter the Token or Key in the box below:

| Service | Where to get it | Maximum pages per book | Features |
|---|---|---|---|
| PaddleOCR | [Baidu AI Studio Access Token](https://aistudio.baidu.com/account/accessToken) | 999 pages | Default option |
| MinerU | [MinerU API Management](https://mineru.net/apiManage/docs) | 600 pages, maximum file size of 200MB |  |
| GLM-OCR | [Zhipu AI Open Platform API Key](https://open.bigmodel.cn/apikey/platform) | Unlimited | Good for recognizing formulas and tables; if you also use Zhipu AI for translation, you don't need to enter a separate key. |

Each card has a "Get Token" or "Get Key" link that takes you directly to the corresponding application page.

After entering the information, click "Test Paddle" (or "Test MinerU" or "Test GLM-OCR") to confirm that the Token is working.

The default OCR service is selected here. You can temporarily change it when adding a PDF, see [Adding a PDF](ingest.md).

## Translation API

### Connection

1. **API Service**: Select the provider from the dropdown menu, and the address will be automatically filled in.

| Provider | Default Model | Where to get the Key |
|---|---|---|
| Qwen | qwen3.8-flash | Alibaba Cloud Tongyi Diannv console |
| DeepSeek | deepseek-flash | [DeepSeek Open Platform](https://platform.deepseek.com/api_keys) |
| Anthropic | claude-sonnet-5 | Anthropic console |
| OpenAI | gpt-5.6-luna | OpenAI console |
| Zhipu AI | GLM-5.3-Flash | [Zhipu AI Open Platform](https://bigmodel.cn/usercenter/proj-mgmt/apikeys) |
| OpenCode Go | deepseek-v4.1-flash | [OpenCode Go Documentation](https://opencode.ai/docs/go/) |
| Custom API | Enter manually | Services compatible with OpenAI or Anthropic format, enter the address and model manually |

2. **API Key**: Paste the Key provided by the provider.

### Model

- **Model**: Select the model to use for translation. The provider will pre-select the default model.
- **Fetch models from provider**: Use the address and Key you entered above to query the provider for available models, and choose one from the list by clicking "Set as Default". You can also select multiple models as "Other Models". The Key is not saved when fetching models.
- **Other Models (optional)**: Enter other models you want to use, separated by commas. You can switch to these models when "Re-translate" in the [book details](book-detail.md#重新翻译) page, and the estimated cost will be displayed next to each model.
- **Concurrency**: The number of translation requests to send simultaneously. A higher number will be faster, but the provider may have rate limits. If you get too many errors, reduce this number. Leave it at the default value if you're unsure.

### Advanced (usually not needed)

- **API Protocol**: Select "Anthropic format" for Anthropic, and "OpenAI Responses format" for all other providers.
- **Thinking Depth**: The default is "Off". You usually don't need the model to "think" when translating. Enabling this will make the process slower and more expensive.

### Test and Save

1. Click "Test API": The software will send a small request using the address, Key, and model you entered. If it's working, it will display "Available"; DeepSeek will also display your balance, and there will be a "Recharge" link if your balance is insufficient.
2. Click "Save API Settings" (this button will say "Save and Start" when you open the page for the first time).

## Troubleshooting

| Message | Cause and Solution |
|---|---|
| Invalid Key or insufficient permissions, service rejected | The Key is incorrect, expired, or invalid. Go back to the provider's website and copy a new one. |
| Cannot connect to this address | Check if the API URL is correct and if you can access the provider's website. |
| Service provider error | There is a problem with the service provider. Try again later. |
| Insufficient balance | Recharge your account on the provider's website. |