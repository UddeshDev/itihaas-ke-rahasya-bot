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
