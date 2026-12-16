# Facebook Page Auto-Poster 🤖

Usa ka agent nga **mo-post sa imong Facebook Page adlaw-adlaw, awtomatik, ug LIBRE**.

Kada adlaw:
1. **Gemini AI** (libre) mosulat og bag-ong post: caption, hashtags, ug text para sa litrato o reel. Dili niya usbon ang mga ideya nga na-post na (gina-save sa `history.json`).
2. Mohimo siya og **litrato** (1080×1350) o **cartoon story reel** (1080×1920, mga 1–1.5 minutos) sa style sa imong "OFW Walang Ipon" reels: gagmay nga cartoon nga karakter, puti nga caption sa ubos nga 2–3 ka pulong matag higayon (dalag ang importante), speech bubbles, tawag nga split screen (SAUDI / PINAS), RULE #1–3 nga naay ipon jar, budget list ug HINDI sign, ug ending nga I-SHARE / I-FOLLOW. **Lalaki nga boses** ang nagsugilon (libre). Flow sa istorya: hook → problema → tambag → 3 ka rules → pagsulay → resulta → aral → i-share.
3. Mo-post sa imong Page pinaagi sa **Facebook Graph API** (libre).
4. **GitHub Actions** (libre) ang modagan ani kada adlaw, bisan patay imong computer.

Rotation (usbon sa `page.yaml`): `reel → image → reel → text → ...`

---

## Unsa ang kinahanglan (tanan libre, walay credit card)

| | Asa kuhaon | Kinahanglan? |
|---|---|---|
| GitHub account | naa na nimo | Oo |
| Gemini API key | https://aistudio.google.com/apikey | Oo |
| Facebook Page ID + Page token | Facebook Developers (Step 3) | Oo |
| Pexels API key | https://www.pexels.com/api/ | Optional (mas nindot ang background) |

---

## STEP 1: Ibutang sa GitHub

1. Adto sa https://github.com/new
2. Repository name: `fb-autoposter`. Pilia ang **Public** (libre ug walay limit ang Actions; ang imong mga key/token dili makita kay naa sa Secrets).
3. I-click **Create repository**.
4. Sa bag-ong repo, i-click **uploading an existing file**. I-extract ang `fb-autoposter.zip`, dayon i-drag **tanan sulod** sa folder (lakip ang `.github` folder) ngadto sa page. I-click **Commit changes**.
   - Sa Windows, kung dili makita ang `.github`: sa File Explorer, View → Show → Hidden items.

## STEP 2: Gemini API key (libre)

1. Adto sa https://aistudio.google.com/apikey, log in sa Google account.
2. **Create API key** → kopyaha.

## STEP 3: Facebook Page token

**A. Paghimo og app (usa ra ka higayon)**
1. Adto sa https://developers.facebook.com → **My Apps** → **Create App**.
2. Pangalan: bisan unsa (pananglitan "Kwentong Pera Poster").
3. Use case: pilia ang **"Manage everything on your Page"** (o "Other" → "Business" kung lahi ang makita).
4. Human mahimo: **App settings → Basic**. Kopyaha ang **App ID** ug **App Secret**. Ibutang sa **Privacy Policy URL**: `https://github.com/IMONG-USERNAME/fb-autoposter/blob/main/PRIVACY.md`. I-save.
5. I-switch ang app gikan **Development** ngadto sa **Live** (switch sa ibabaw). Importante ni: ang post gikan sa app nga naa pa sa Development mode basin dili makita sa publiko.

**B. Pagkuha og token nga dili mo-expire**
1. Adto sa https://developers.facebook.com/tools/explorer
2. Sa tuo: **Meta App** = imong app. **User or Page** = User Token.
3. **Permissions**: idugang `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`.
4. **Generate Access Token** → mo-popup ang Facebook → pilia ang imong Page → Allow. Kopyaha ang token.
5. Adto sa https://developers.facebook.com/tools/debug/accesstoken → i-paste → **Debug** → sa ubos i-click **Extend Access Token** → kopyaha ang bag-o (long-lived) nga token.
6. Balik sa Graph API Explorer. I-paste ang long-lived token sa "Access Token" box. Sa query box isulat `me/accounts` → **Submit**.
7. Makita nimo imong Page. Kopyaha:
   - `"id"` → mao ni ang **FB_PAGE_ID**
   - `"access_token"` → mao ni ang **FB_PAGE_TOKEN** (dili ni mo-expire)

> Alternatibo: kung naa kay Python, `python get_page_token.py` (mangayo og App ID, App Secret, ug token gikan sa B.4).

⚠️ Ayaw ipakita kang bisan kinsa ang Page token. Kung naay makakuha, maka-post sila sa imong Page.

## STEP 4: Pexels key (optional, libre)

https://www.pexels.com/api/ → sign up → **Your API Key** → kopyaha.

## STEP 5: Ibutang ang mga key sa GitHub Secrets

Sa imong repo: **Settings → Secrets and variables → Actions → New repository secret**. Himoa kining upat:

| Name | Value |
|---|---|
| `GEMINI_API_KEY` | gikan sa Step 2 |
| `FB_PAGE_ID` | gikan sa Step 3 |
| `FB_PAGE_TOKEN` | gikan sa Step 3 |
| `PEXELS_API_KEY` | gikan sa Step 4 (optional) |

## STEP 6: Sulayi!

1. Sa repo: **Actions** tab → kung mangutana, i-click **I understand my workflows, enable them**.
2. Sa wala: **Auto post to Facebook Page** → **Run workflow**.
3. **Sulay una (walay i-post):** i-check ang **Dry run**, pilia format `reel` → **Run workflow**. Human sa 2–3 minutos, ablihi ang run → sa ubos naay **Artifacts** → i-download para makita ang reel ug caption.
4. **Tinuod nga post:** Run workflow pag-usab nga wala ang Dry run. Tan-awa imong Page!

Human ana, **awtomatik na siya kada adlaw sa 9:00 AM** (oras sa Pilipinas).

---

## Pag-update sa bag-ong version

1. I-extract ang bag-ong `fb-autoposter.zip`.
2. Sa imong GitHub repo: **Add file → Upload files** → i-drag tanan sulod sa folder (lakip `.github` ug `autoposter`) → **Commit changes**. Ang daan nga files mapulihan; ang imong Secrets ug `history.json` dili matandog.

## Pag-usab sa settings

Tanan naa sa **`page.yaml`** (sa GitHub, i-click ang file → lapis nga icon → usba → Commit):
- `topic`, `language`, `tone`, `content_ideas`, `avoid` – unsa ug giunsa pagsulat
- `formats` – rotation, pananglitan `[reel, reel, image]` para mas daghang reels
- `colors` – kolor sa background ug accent
- `story_list` – listahan sa specific nga topic nga sundon sunod-sunod
- Para sa legend stories, tan-awa ang `page.legends.example.yaml`.

**Oras / pila ka post kada adlaw:** usba ang `cron` sa `.github/workflows/autopost.yml`. UTC ang oras (oras sa PH minus 8):
- `"0 1 * * *"` = 9:00 AM
- `"0 4 * * *"` = 12:00 PM
- `"0 11 * * *"` = 7:00 PM
Pwede magbutang og daghang `- cron:` lines. Ang GitHub usahay malangan og pipila ka minuto.

**Boses sa reels:** `voice` sa `page.yaml`. Libre nga Microsoft Edge voice: `fil-PH-AngeloNeural` (lalaki, default) o `fil-PH-BlessicaNeural` (babaye). `voice_rate` para sa kapaspas.

**Gitas-on sa reel:** `reel_beats` (26 ≈ 1.5 minutos).

**Music (optional):** boses ra ang default. Kung gusto og music, ibutang ang libre nga `.mp3` sa `music/` folder ug ibutang `music_volume: 0.1`.

## Kung naay problema

Ablihi ang failed run sa **Actions** → ang pula nga step → basaha ang `ERROR:` line.
- `GEMINI_API_KEY is not valid` → himo og bag-ong key (Step 2).
- `token expired or is wrong` → balika Step 3B.
- `belongs to ... not Page` → personal token imong gibutang, dili Page token. Gamita ang `access_token` gikan sa `me/accounts`.
- `missing permission` → balika Step 3B, siguroha ang tulo ka permissions.
- `HTTP 429` → naigo ang libre nga limit sa Gemini sa adlaw; mosulay ra siya sa lain nga libre nga model, ug ugma okay na.

## Limitasyon (tinuod nga sitwasyon)

- Ang cartoon sa reels kay gi-drawing sa code (flat style, mo-blink, mo-lihok ang baba sa nagsulti, mo-pop ang text). Dili ni AI-generated nga video kay ang AI video generators dili libre.
- Ang Gemini free tier naay daily limit, pero 1–3 ka post kada adlaw layo pa kaayo sa limit. Sa free tier, basin gamiton sa Google ang imong prompts para sa training (walay personal nga data sa imong prompts).
- Basaha usahay ang mga post. Ang AI usahay masayop, labi na sa numero o petsa.

---

### English summary
Daily Facebook Page auto-poster. Gemini (free tier, default gemini-3.5-flash-lite) writes the post, Pillow/ffmpeg render a 4:5 image or a 9:16 animated cartoon story reel with free TTS voiceover (edge-tts, Google Translate voice as backup), subtitles and optional music, and the Graph API publishes it (`/feed`, `/photos`, `/video_reels`). GitHub Actions runs it on a cron. Configure in `page.yaml`, secrets in GitHub Actions secrets. Local run: `pip install -r requirements.txt`, set env vars from `.env.example`, then `python -m autoposter --dry-run [--format reel|image|text]`, or `--check` to verify the Page token. Tests: `pytest`.
