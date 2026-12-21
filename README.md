# The White Horse Inn website

Static website for the White Horse Inn, Saintfield. The owner updates menus, offers, opening hours, the announcement banner and the gallery through **Pages CMS** at `/admin`, and doesn't need to touch code.

## How it fits together

```
content/*.json   ← what the owner edits (through Pages CMS)
src/             ← page templates (layout + one file per page)
css/ js/         ← styles and scripts
images/          ← photos (the owner's uploads land here too)
menus/           ← menu PDFs (the owner's uploads land here too)
build.py         → combines all of the above into _site/
scripts/read_cocktails.py ← reads the cocktails out of a new No.55 drinks list PDF
.pages.yml       ← defines the admin forms
.github/workflows/deploy.yml ← builds and publishes to GitHub Pages on every push
.github/workflows/cocktails.yml ← runs read_cocktails.py when a menu is uploaded
```

When the owner saves in Pages CMS, it commits to GitHub. GitHub Actions runs `python3 build.py` and publishes to GitHub Pages, and the change is live a minute or two later.

## Working on it locally

```sh
python3 build.py --serve     # build, then preview at http://localhost:8000
```

Python 3.9 or newer, nothing to install. Edit the files in `src/`, `css/`, `js/` or `content/`, never `_site/`, which is rebuilt every time.

Placeholders like `{{menu_cards}}` in `src/` are filled from `content/` by `build.py`. A mistyped placeholder stops the build with an error, so a broken page never goes live. If a menu PDF or photo is missing, the build prints a warning and leaves that link out.

### The No.55 cocktails read themselves from the drinks list

When a new No.55 drinks list PDF is uploaded, `.github/workflows/cocktails.yml` runs `scripts/read_cocktails.py`, which reads the cocktail page and updates `content/no55_cocktails.json` (the **No.55: Cocktails** admin form), then republishes. It reads the fonts the PDF records: bold names, italic ingredients, a larger bold section heading, and the small "£" price line. The top of the script explains the details. It uses no AI and no paid service, and the PDF library's versions are pinned in `scripts/requirements.txt`.

It only re-reads when the drinks list changes, so hand edits in the form stay until the next new list, and cocktails switched off in the form stay off. If a PDF doesn't fit the usual design (for example after a full menu redesign), it changes nothing and the run fails. The failure shows in GitHub Actions and in the `sites` dashboard, and the site keeps the previous list.

```sh
uv run --with-requirements scripts/requirements.txt python scripts/read_cocktails.py --check   # read the current PDF, write nothing
```

## Security

- **Text is made safe:** everything from `content/` is escaped before it goes into a page, so text typed into the admin can't add code to the site.
- **Uploads are restricted:** links are only made to files inside `images/` or `menus/` of a safe type (PDF, JPG, PNG, WebP, GIF). Anything else (SVG, HTML, `javascript:` links, paths outside those folders) is left out with a warning, and unsafe files in the upload folders are never published. The admin's upload boxes only accept those types too.
- **Content-Security-Policy:** a policy tag on every page lets browsers run scripts only from this site, and load only Google Fonts and the Google Maps embed from elsewhere. GitHub Pages can't send custom security headers, so the policy is set in the page itself. Preview locally with `--serve`, because opening the files straight from disk may break under the policy.
- **Pinned actions:** the deploy workflow uses GitHub Actions pinned to exact commits, and Dependabot (`.github/dependabot.yml`) opens a monthly pull request when one has an update.
- **Protected main branch:** a ruleset on `main` blocks force-pushes and deletion. Normal pushes and admin saves still work.
- **Accounts:** the real risk is someone getting into an account. Use two-factor authentication (2FA) on your GitHub account, on the owner's email (it's his admin login), and on the domain registrar. When connecting Pages CMS, give its GitHub app access to **this repo only**.

## Hosting

The site is hosted on **GitHub Pages**, published by `.github/workflows/deploy.yml` on every push to `main`. Build logs are in the repo's **Actions** tab. If a build fails, the previous version stays live.

### Preview mode (the current setting)
The workflow runs `python3 build.py --preview`. That adds a "Concept redesign: not the official website" strip to every page, linking to the real site, and tells search engines not to index it. The concept copy can be shown to the owner without anyone mistaking it for the pub's real website.

### Going live, once the owner has approved it
1. **Pages CMS:** go to <https://app.pagescms.org>, sign in with GitHub, install the Pages CMS GitHub app on this repo, and open the project.
2. **Invite the owner:** in Pages CMS, go to *Collaborators → Invite collaborator* and enter the owner's email. The owner signs in with that email address and doesn't need a GitHub account.
3. **Remove `--preview`** from `.github/workflows/deploy.yml` and push.
4. **Domain:** in the repo's *Settings → Pages → Custom domain*, enter `www.whitehorsesaintfield.com`, add the DNS records GitHub shows you at the domain registrar, and tick *Enforce HTTPS*. Leave the email (MX/TXT) records untouched. Keep Squarespace for 2–3 weeks as a fallback, then cancel the website plan, but not the domain if it's registered there.

## Owner's guide: updating the website

Go to **whitehorsesaintfield.com/admin** and sign in with your email.

| To… | Open | Then |
|---|---|---|
| Replace a menu | **Menus** | Find that menu's upload box (e.g. *White Horse: All Day Menu*), upload the new PDF or photo, **Save** |
| Add a seasonal menu (e.g. Valentine's) | **Menus** | Under *Seasonal & extra menus*, press **Add an entry**, type the name, upload the file, **Save** |
| Take a seasonal menu down | **Menus** | Remove it from *Seasonal & extra menus*, **Save** |
| Change the No.55 cocktails | **Menus**, then **No.55: Cocktails** if needed | Usually nothing: upload the new No.55 drinks list under **Menus** and the cocktails update themselves a couple of minutes later. To change them by hand, add, edit or drag cocktails into order under **No.55: Cocktails**, **Save**. To start a section like *Margarita Classics*, type the heading on its first cocktail. To take one off for a while, switch off *Show on the website* instead of deleting it. The section resizes itself for however many there are, and disappears if none are showing |
| Change an offer | **Offers** | Edit, add or remove an offer, **Save** |
| Change opening hours | **Opening hours** | Edit the days and times, **Save** |
| Post a notice (e.g. closures) | **Announcement banner** | Type the message, switch on **Show the banner**, **Save**. Switch it off afterwards |
| Add a photo | **Gallery** | **Add an entry**, upload the photo, add a caption, **Save** |

Changes appear on the website within about a minute.
