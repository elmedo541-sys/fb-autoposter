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
4. **Tinuod nga post:** Run workflow pag-usab nga wala ang Dry run, ug i-check ang **Post right away**. Tan-awa imong Page!

Human ana, **awtomatik na siya kada adlaw** sa mga oras nga naa sa `post_times` sa `page.yaml`.

---

## TikTok (optional)

Ang parehas nga reel ipadala usab sa TikTok. **Importante:** ang TikTok motugot ra og automatic nga *public* post kung i-approve (audit) nila ang imong app. Samtang wala pa, gamita ang `tiktok: "inbox"`: mosulod ang reel sa imong TikTok inbox isip draft, i-tap lang ang notification ug **Post**.

**A. Paghimo og TikTok app (libre)**
1. Adto sa https://developers.tiktok.com → log in gamit imong TikTok → **Manage apps** → **Connect an app**.
2. Butangi og icon, ngalan, category ug description. Ibutang:
   - Terms of Service URL: `https://github.com/IMONG-USERNAME/fb-autoposter/blob/main/TERMS.md`
   - Privacy Policy URL: `https://github.com/IMONG-USERNAME/fb-autoposter/blob/main/PRIVACY.md`
   - Platform: **Web**, website: `https://github.com/IMONG-USERNAME/fb-autoposter`
3. **Add products**: **Login Kit** ug **Content Posting API**. Sa Content Posting API, i-ON ang **Direct Post**.
4. Sa Login Kit, Redirect URI: `https://github.com/IMONG-USERNAME/fb-autoposter`
5. Scopes: `user.info.basic`, `video.upload`, `video.publish`.
6. Para makasulay dayon: i-click ang **Sandbox** → Create → idugang imong TikTok account sa **Target users**. Gamita ang Client key ug Client secret sa sandbox.
7. Inig andam na: **Submit for review**. Human ma-approve, i-apply ang **Direct Post audit** sa Content Posting API page para mahimong public ang automatic post.

**B. GitHub token (para ma-save ang TikTok login nga mo-renew kada adlaw)**
1. https://github.com/settings/personal-access-tokens/new
2. Repository access: **Only select repositories** → `fb-autoposter`
3. Permissions → **Secrets**: **Read and write** → Generate → kopyaha.

**C. Idugang sa GitHub Secrets** (Settings → Secrets and variables → Actions):

| Name | Value |
|---|---|
| `TIKTOK_CLIENT_KEY` | Client key sa TikTok app |
| `TIKTOK_CLIENT_SECRET` | Client secret sa TikTok app |
| `TIKTOK_REDIRECT_URI` | `https://github.com/IMONG-USERNAME/fb-autoposter` |
| `GH_SECRETS_TOKEN` | ang token gikan sa B |

**D. I-connect ang TikTok**
1. **Actions → Connect TikTok → Run workflow** (walay sulod).
2. Ablihi ang run → sa **Summary** naay link. Ablihi, log in sa TikTok, **Authorize**.
3. Mo-adto ka sa GitHub page; kopyaha ang **tibuok address** sa browser (naay `code=`).
4. Sulod sa 5 minutos: **Run workflow** pag-usab, i-paste sa `redirected_address`. Kung "OK: TikTok connected", human na.

**E.** Sa `page.yaml`, ilisi ang `tiktok: "off"` ug `tiktok: "inbox"`. Inig approve sa audit, `tiktok: "direct"`.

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

**Oras / pila ka post kada adlaw:** usba ang `post_times` sa `page.yaml`, oras sa Pilipinas, 24-hour ug naay quotes:
- `["09:00", "12:00", "18:00", "21:00"]` = 9 AM, 12 NN, 6 PM, 9 PM (4 ka post kada adlaw)
- `["12:00", "20:30"]` = duha ra kada adlaw

Andamon sa agent daan ang mga reel (hangtod 30 ka oras una), ug si Facebook ang mo-post sa saktong oras. Busa bisan malangay ang GitHub, sakto gihapon ang post. Ang `cron` sa `.github/workflows/autopost.yml` mao ra ang oras sa pag-andam, dili na kinahanglan usbon. Kung usbon nimo ang settings, ang mga reel nga naandam na dili na mausab. Makita ug matanggal sila sa Meta Business Suite → **Planner**.

**Makakat-on sa resulta:** `learn: true` sa `page.yaml`. Basahon sa agent ang views, likes, comments ug shares sa matag reel (human sa 2 ka adlaw), ug mas dako ang tsansa sa mga topic nga kusog. Mosulay gihapon siya og bag-o. Para makita ang resulta nga walay i-post: Run workflow → i-check ang `stats_only`.

**Boses sa reels:** `voice` sa `page.yaml`. Libre nga Microsoft Edge voice: `fil-PH-AngeloNeural` (lalaki, default) o `fil-PH-BlessicaNeural` (babaye). `voice_rate` para sa kapaspas.

**Gitas-on sa reel:** `reel_beats` (26 ≈ 1.5 minutos).

**3D nga itsura:** `render_style: "3d"` sa `page.yaml` (default). Blocky 3D nga mga character nga molakaw, mostorya, mohatag ug moihap og kwarta, mosaulog, ug uban pa, sulod sa 3D nga balay, barangay, tindahan o opisina. Ang mga lihok daan nang gihimo (naa sa `autoposter/assets3d/`), busa libre ug paspas gihapon sa GitHub. `"2d"` = ang daan nga cartoon.

**Makita ang gihisgutan:** kung ang linya mohisgot og pitaka, kwarta, cellphone/Shopee, parsela, alkansya, listahan/bill, motor o pagkaon, makita kini sa eksena: gunitan sa character (pitaka, cellphone screen, parsela) ug ipakita usab sa lingin nga card sa taas. Ang AI gisultihan pud nga himoon ang story nga realistic: tinuod nga presyo ug sweldo, hinay-hinay nga pagbag-o, walay milagro.

**Klase sa reel:** `reel_style` sa `page.yaml`: "tips" (money tips nga naay acting ug MALI vs TAMA), "story" (istorya nga naay Part 1, 2, 3), o "mix" (salitan). Ang itsura sa character: `char_style` "stick" o "round".

**Inspiration story ug uban pa:** `reel_kinds` sa `page.yaml`: "inspire" (usa ka kompleto nga inspiration story matag reel), "tips", "talk", "diskarte". Magsalitan sila; tangtanga sa lista ang dili nimo gusto. Kung ang usa ka klase mao ang katunga sa lista (sama sa "inspire" karon), mogawas siya matag ikaduha nga reel. Himo-himo ra ang mga istorya, ug naa kanay nota sa caption nga kathang-isip.

**Boses sa narrator:** usba sa `page.yaml`: `voice_rate` (kapaspas, "-10%" mas hinay) ug `voice_pitch` ("-8Hz" mas baga, "+0Hz" natural).

**Background music:** naa na'y music nga mosunod sa feeling sa story (malipayon, masulub-on, kulba, paglaum, kataw-anan, kalma). Ang agent mismo ang mohimo sa music, libre ug walay copyright. Mohinay ang music kung mostorya ang boses.
- Mas hinay o kusog: usba ang `music_volume` sa `page.yaml` (0.15 hinay, 0.3 default, 0.45 kusog). `0` = boses ra.
- Gusto nimo imong kaugalingong music? Ibutang ang libre nga `.mp3` sa `music/happy/`, `music/sad/`, `music/tense/`, `music/hopeful/`, `music/funny/` o `music/calm/` folder.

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
Daily Facebook Page auto-poster. Gemini (free tier, default gemini-3.5-flash-lite) writes the post, Pillow/ffmpeg render a 4:5 image or a 9:16 animated cartoon story reel with free TTS voiceover (edge-tts, Google Translate voice as backup), subtitles and mood-matched synthesized background music (numpy, ducked under the voice; override per mood with music/<mood>/*.mp3), and the Graph API publishes it (`/feed`, `/photos`, `/video_reels`). GitHub Actions runs it on a cron. Configure in `page.yaml`, secrets in GitHub Actions secrets. Local run: `pip install -r requirements.txt`, set env vars from `.env.example`, then `python -m autoposter --dry-run [--format reel|image|text]`, or `--check` to verify the Page token. Tests: `pytest`.
