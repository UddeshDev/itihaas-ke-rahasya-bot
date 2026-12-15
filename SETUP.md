# Setup Guide (one-time, ~30-40 minute)

## 1. YouTube channel
- Naya channel banao (naam: `Itihaas Ke Rahasya`).
- Phone number verify karo (taaki 15 minute se lambi video upload ho sake).

## 2. Gemini API key (free)
- https://aistudio.google.com/apikey kholo, key banao.
- Ye `GEMINI_API_KEY` secret hai.

## 3. Google Cloud + YouTube OAuth (upload ke liye)
1. https://console.cloud.google.com kholo, naya project banao.
2. **APIs & Services -> Library** me `YouTube Data API v3` enable karo.
3. **OAuth consent screen** bharo: User type `External`, apna email test user me add karo. Publishing status ko **In production** kar do. (Testing me refresh token 7 din me expire ho jata hai.)
4. **Credentials -> Create credentials -> OAuth client ID -> Desktop app**. Client ID aur Client Secret copy karo.
5. Apne computer pe:
   ```
   pip install google-auth-oauthlib
   python auth_youtube.py
   ```
   Browser me channel wale Google account se login karo. Script `YT_REFRESH_TOKEN` print karegi.

## 4. GitHub repo
1. Naya **public** repo banao (public = Actions unlimited free). Private bhi chalega (2,000 minute/month free; ek video ~8-12 minute leta hai).
2. Ye saare files repo me push karo.
3. **Settings -> Secrets and variables -> Actions -> Secrets** me add karo:
   - `GEMINI_API_KEY`
   - `YT_CLIENT_ID`
   - `YT_CLIENT_SECRET`
   - `YT_REFRESH_TOKEN`
   - Optional: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (alert ke liye)
4. **Settings -> Actions -> General -> Workflow permissions** me **Read and write permissions** on karo (history commit ke liye).

## 5. Pehla test
1. Repo me **Actions -> Daily YouTube Video -> Run workflow** kholo.
2. Pehle `dry_run` on karke chalao. Bot video banayega par upload nahi karega. Neeche artifact (`video-output-...`) se video, thumbnail aur script download karke check karo.
3. Sab theek lage to dobara `dry_run` off karke chalao. Video channel pe upload ho jayegi.
4. Uske baad bot roz 7 PM IST pe khud chalega. Kuch nahi karna.

## Apne topics dena ho to

`topics_queue.json` me Hindi topics ki list add karo. Bot pehle queue se topic leta hai. Queue khatam ho jaye to AI khud naya topic chunta hai. Jo topic use ho gaya, bot usse queue se hata deta hai.

## Settings (optional)

GitHub me **Settings -> Secrets and variables -> Actions -> Variables** me ye badal sakte ho:

| Variable | Default | Kaam |
|---|---|---|
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Script likhne wala model |
| `TTS_VOICE` | `hi-IN-MadhurNeural` | Female voice: `hi-IN-SwaraNeural` |
| `SCENE_COUNT` | `10` | Video me kitne scenes |
| `TARGET_WORDS` | `950` | Script ki lambai (video ~6-7 min) |

## Free plan ki limits (dhyan rakho)

- **Gemini free tier**: daily request limit hoti hai. Limit aaye to bot 20-40 second ruk ke retry karta hai.
- **edge-tts**: Microsoft ka official API nahi hai. Kabhi slow ya band ho sakta hai. Fail hone pe bot 4 baar retry karta hai aur phir Telegram alert bhejta hai.
- **Pollinations image**: free service hai, kabhi fail hoti hai. Tab bot placeholder image use karta hai, video phir bhi ban jati hai.
- **GitHub Actions**: cron kabhi 5-15 minute late chal sakta hai. Ye normal hai.
- **YouTube rules**: har video ka script naya hota hai. Monetization ke liye YouTube ke rules follow karo: realistic AI content pe disclosure (bot description me line daalta hai; YouTube Studio me upload ke baad AI use toggle bhi check kar sakte ho), aur mass-produced template content se bacho.
