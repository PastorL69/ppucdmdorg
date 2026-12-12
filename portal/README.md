# The author portal

Authors of Serum colorizations sign in with GitHub at `/serum/authors/edit/` and change their profile and
colorizations there: text, pictures, screenshots, a new version with a new `.cROMc` file, or a new colorization.

```
 the portal page ──────► portal worker (Cloudflare) ──────► GitHub
 (static, on the site)    · sign-in with GitHub              · draft release with the .cROMc file
                          · file upload                      · branch portal/<login> + pull request
                                                                        │
                          .github/workflows/portal.yml ◄────────────────┘
                          · tools/portal_apply.py applies the change to data/serum/authors/<id>.yml
                          · builds the site to check it
                          · verified author: merges, and deploy.yml publishes the site
                          · anyone else: label "portal: review", for you to merge or close
```

**Who is verified:** an author whose file in `data/serum/authors/` has `github: <their login>`. A first
submission (a new author, or "this is my profile") sets that field, and is always held for review: merging
it is how you verify someone. After that, their changes to their own profile and colorizations go live by
themselves. Removing a colorization or changing its authors is always held for review.

Until the portal is set up, `/serum/authors/edit/` shows the old form, which builds a GitHub issue.

## Files

| File | What it is |
| --- | --- |
| `theme/partials/portal.html`, `theme/assets/js/portal.js` | The portal page |
| `hooks/serum.py` | Writes `/serum/portal-data.json`, the data the portal page starts from |
| `portal/worker.js` | The worker: one file, no dependencies |
| `.github/workflows/portal.yml` | Applies, checks and merges a submission |
| `tools/portal_apply.py` | Applies a submission to the data, and decides if it needs a review |
| `tools/serum_data.py` | Reads and writes the author files |
| `portal/mock_api.py` | A stand-in for the worker, to try the portal on your own computer |

## Setting it up

You need a Cloudflare account (the free plan is enough) and admin rights on the repo.

### 1. Create the GitHub App

GitHub → Settings → Developer settings → GitHub Apps → **New GitHub App** (under your own account, or under
the organization that owns the repo).

- **Name:** for example `PPUC/DMD author portal`. Authors see it when they sign in.
- **Homepage URL:** `https://ppucdmd.org/serum/authors/edit/`
- **Callback URL:** leave it for now; you set it in step 3.
- **Expire user authorization tokens:** on. **Request user authorization (OAuth) during installation:** off.
- **Webhook:** off (uncheck "Active").
- **Repository permissions:** Contents: *Read and write*, Pull requests: *Read and write*, Issues: *Read and
  write* (for the labels), Metadata: *Read-only*. No account permissions: the sign-in asks for nothing.
- **Where can this app be installed:** *Any account*. This must be public: GitHub lets only the owner
  sign in to a private app owned by a user. It is harmless: someone who installs it elsewhere gives it
  access to their own repo, and the worker only ever uses this one.

After creating it:

- note the **App ID** and the **Client ID**;
- **Generate a new client secret**, and note it;
- **Generate a private key**: a `.pem` file downloads;
- **Install App** → only the `ppucdmdorg` repo.

### 2. Create the worker

Cloudflare dashboard → Workers & Pages → **Create** → Worker → "Hello world" → name it, for example
`ppucdmd-portal` → Deploy. Then **Edit code**, replace everything with the contents of `portal/worker.js`,
and **Deploy**.

Its address is something like `https://ppucdmd-portal.<your-account>.workers.dev`. (You can give it a
nicer one later, such as `portal.ppucdmd.org`, under Settings → Domains & Routes, if the domain is on
Cloudflare.)

Settings → **Variables and secrets**:

| Name | Type | Value |
| --- | --- | --- |
| `REPO` | Text | `PastorL69/ppucdmdorg` |
| `ALLOWED_ORIGINS` | Text | `https://ppucdmd.org` (add `,http://127.0.0.1:8000` to try it locally) |
| `GITHUB_APP_ID` | Text | the App ID |
| `GITHUB_CLIENT_ID` | Text | the Client ID |
| `GITHUB_CLIENT_SECRET` | Secret | the client secret |
| `GITHUB_APP_PRIVATE_KEY` | Secret | the whole `.pem` file, including the `-----BEGIN` and `-----END` lines |
| `SESSION_SECRET` | Secret | a long random text, for example from `python -c "import secrets; print(secrets.token_urlsafe(48))"` |

### 3. Set the callback URL

Back in the GitHub App settings: **Callback URL** = `<worker address>/callback`, for example
`https://ppucdmd-portal.<your-account>.workers.dev/callback`. Save.

### 4. Tell the repo

Repo → Settings → Secrets and variables → Actions:

- **Variables:** `PORTAL_APP_ID` = the App ID; `PORTAL_API` = the worker address (no `/` at the end).
- **Secrets:** `PORTAL_APP_PRIVATE_KEY` = the whole `.pem` file.

If `main` is protected by a branch rule or ruleset that requires reviews, add the App to its bypass list,
or verified authors' changes stay waiting.

The next deploy turns the portal on (`PORTAL_API` makes `/serum/authors/edit/` show the portal instead of
the old form, and adds the portal to the privacy policy). Run the **Deploy ppucdmd.org to GitHub Pages** workflow by hand to do it now.

### 5. Try it

Open `https://ppucdmd.org/serum/authors/edit/` and sign in. As yourself, you are a new author or can claim
a profile: send something, and a pull request labelled `portal: review` appears. Merge it, and your next
change goes live by itself within a few minutes.

## Day to day

- **Verify an author:** merge their first pull request (label `portal: review`). Check that the GitHub
  account fits the profile they claim; when in doubt, ask them on Discord.
- **Verify someone without the portal:** add `github: <login>` to their file in `data/serum/authors/`.
- **Undo a change:** revert the merge commit, as with any other change.
- **Refused** (label `portal: refused`): the submission broke a rule, for example someone changed a
  profile that is not theirs. The pull request says why.
- **Uploaded files:** a `.cROMc` file waits in a draft release (only visible to people with write access to the repo) and is
  published when its pull request is merged, or deleted when it is closed. Drafts that were never sent
  are deleted after two days.

## What keeps it safe

- **Who someone is** comes only from the GitHub sign-in, never from the page: the worker signs the session,
  and writes the login and the GitHub account number into the submission itself.
- **What they may change** is decided by `tools/portal_apply.py`, from the data: only the profile linked
  to their account (`github:` and `github_id:`; a login can be renamed and taken by someone else, the
  number cannot), and only colorizations they are an author of. Links to the GitHub account, file
  addresses, picture paths and page names cannot be set through the portal at all. Claims, new authors,
  removing a colorization and changing its authors always wait for a review. A profile that is already
  linked cannot be claimed.
- **What a submission may contain:** the workflow refuses a portal branch that touches anything but
  `portal/request.json` and `portal/uploads/`, and merges only the exact commit it checked.
- **Uploaded files:** a submission can only name draft releases the portal made for that same author;
  the workflow publishes or deletes only those, never a published release. At most 10 uploads per author
  a day.
- **Texts** are escaped everywhere: every template escapes what it prints (`hooks/serum.py` turns this
  on), so a name or description can never become HTML or a script. Mark only HTML written in this repo
  with `| safe`, never anything that comes from the author files.
- **Keep it that way:** never give the GitHub App the *Workflows* permission, keep the `.pem` key and the
  Worker's secrets only in Cloudflare and the repo secret, and use two-factor sign-in on GitHub and
  Cloudflare: whoever controls either can write to the repo. After a change to `portal/worker.js`, paste
  it into the Cloudflare dashboard again.

## Trying it on your own computer

No GitHub or Cloudflare needed: `portal/mock_api.py` signs you in as any login you type, and applies a
submission to a temporary copy of the data, never to the repo.

```
python portal/mock_api.py
```

and in a second terminal (PowerShell):

```
$env:PORTAL_API="http://127.0.0.1:8788"; mkdocs serve
```

Then open http://127.0.0.1:8000/serum/authors/edit/. Sign in as `mkalkbrenner` to be a verified author
(mk47), or as any other name to be a new one. The mock prints what the workflow would write in the pull
request, and where it put the changed files.
