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
.pages.yml       ← defines the admin forms
.github/workflows/deploy.yml ← builds and publishes to GitHub Pages on every push
```

When the owner saves in Pages CMS, it commits to GitHub. GitHub Actions runs `python3 build.py` and publishes to GitHub Pages, and the change is live a minute or two later.

## Working on it locally

```sh
python3 build.py --serve     # build, then preview at http://localhost:8000
```

Python 3 only, nothing to install. Edit the files in `src/`, `css/`, `js/` or `content/`, never `_site/`, which is rebuilt every time.

Placeholders like `{{menu_cards}}` in `src/` are filled from `content/` by `build.py`. A mistyped placeholder stops the build with an error, so a broken page never goes live. If a menu PDF or photo is missing, the build prints a warning and leaves that link out.

## Hosting

The site is hosted on **GitHub Pages**, published by `.github/workflows/deploy.yml` on every push to `main`. Build logs are in the repo's **Actions** tab. If a build fails, the previous version stays live.

### Preview mode (the current setting)
The workflow runs `python3 build.py --preview`. That adds a "Concept redesign: not the official website" strip to every page, linking to the real site, and tells search engines not to index it. The concept copy can be shown to the owner without anyone mistaking it for the pub's real website.

### Going live, once the owner has approved it
1. **Pages CMS:** go to <https://app.pagescms.org>, sign in with GitHub, install the Pages CMS GitHub app on this repo, and open the project.
2. **Invite the owner:** in Pages CMS, go to *Collaborators → Invite collaborator* and enter the owner's email. The owner signs in with that email address and doesn't need a GitHub account.
3. **Remove `--preview`** from `.github/workflows/deploy.yml` and push.
4. **Domain:** in the repo's *Settings → Pages → Custom domain*, enter `www.whitehorsesaintfield.com`, add the DNS records GitHub shows you at the domain registrar, and tick *Enforce HTTPS*. Once it's working, cancel Squarespace. If the domain was bought through Squarespace, transfer it to another registrar first.

## Owner's guide: updating the website

Go to **whitehorsesaintfield.com/admin** and sign in with your email.

| To… | Open | Then |
|---|---|---|
| Put up a new menu | **Menus** | Open the menu, click the PDF, upload the new one, **Save** |
| Add a menu (e.g. Valentine's) | **Menus** | **Add an entry** under White Horse menus, fill it in, **Save** |
| Change an offer | **Offers** | Edit, add or remove an offer, **Save** |
| Change opening hours | **Opening hours** | Edit the days and times, **Save** |
| Post a notice (e.g. closures) | **Announcement banner** | Type the message, switch on **Show the banner**, **Save**. Switch it off afterwards |
| Add a photo | **Gallery** | **Add an entry**, upload the photo, add a caption, **Save** |

Changes appear on the website within about a minute.
