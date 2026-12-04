"""The step-by-step playbook Claude follows to set up Google Cloud for the user in a browser."""

BROWSER_PLAYBOOK = """\
# Set up gmail-multi for the user (browser path)

Goal: create the user's own Google OAuth client, save it with `save_oauth_client`, then connect
their Gmail accounts with `connect_account`. The user only signs in to Google and ticks one
agreement box. You do the rest in a browser. It takes about 5 minutes.

You need a browser tool you can click and read with (for example Claude in Chrome, the Claude
desktop app's built-in browser, or computer use). If you have none, give the user the manual
path at the end instead.

## Before you start
Ask the user which Gmail addresses they want to connect. You'll add each one as a test user.

## Rules
- Never type a password or a 2-step code. When a Google sign-in page appears, ask the user to sign in
  themselves, then carry on.
- Dismiss any "free trial" banner. Never start a trial or add billing: none of this needs it.
- The data-policy checkbox is the user's agreement. Ask them to tick it, or tick it only after they
  have said yes in chat.
- Don't repeat the client secret in chat.
- Read pages as text where you can. The console loads slowly, so wait a few seconds after each
  click and check that the step really happened before moving on.

## Steps
1. Open https://console.cloud.google.com/projectcreate and get the user signed in.
   Set Project name to `gmail-multi-mcp` and click Create. The project ID is NOT the name (it looks
   like `word-word-123456-a1`): read it from the URL or the notification after creation.
   Use `?project=<PROJECT_ID>` on every URL below.
2. Open https://console.cloud.google.com/apis/library/gmail.googleapis.com?project=<PROJECT_ID>
   and click Enable. Done when the page shows "Disable API" or API details.
3. Open https://console.cloud.google.com/auth/overview/create?project=<PROJECT_ID>
   - App information: App name `gmail-multi-mcp`; User support email: pick the user's address. Next.
   - Audience: choose External. Next.
   - Contact information: type the user's address and press Enter. Next.
   - Finish: the user ticks "I agree to the Google API Services: User Data Policy". Then click Create.
4. Open https://console.cloud.google.com/auth/audience?project=<PROJECT_ID>
   Under Test users click "Add users", type each address from "Before you start", pressing Tab
   after each one so it becomes a chip, then click Save. Reload the page and check that the addresses
   are listed: a first Save sometimes doesn't stick, so repeat if they're missing.
5. Open https://console.cloud.google.com/auth/clients/create?project=<PROJECT_ID>
   Application type: Desktop app. Name: `gmail-multi-mcp desktop`. Click Create.
   The "OAuth client created" dialog shows the Client ID (ends in .apps.googleusercontent.com) and the
   Client secret (starts with GOCSPX-). Read both from the page.
6. Call `save_oauth_client` with client_id, client_secret and project_id.
7. For each address, call `connect_account` with a short alias (e.g. personal, work) and
   email_hint set to the address. It opens a Google sign-in in the user's DEFAULT browser, which may
   not be the one you're driving. Tell the user to pick the account, click Continue on the "Google
   hasn't verified this app" notice, and allow access. Connect one account at a time.
8. Call `list_accounts` to confirm, and tell the user they're set.

## Problems
- "Access blocked: ... has not completed the Google verification process": that address isn't a
  test user. Add it (step 4) and call `connect_account` again.
- Logins expire after 7 days while the app is in Testing mode. When a tool says a login expired,
  call `connect_account` for that account again.

## Manual path (no browser tool)
The user runs this in a terminal. It opens each page and says what to click:
    uvx --from git+https://github.com/termvato/gmail-multi-mcp gmail-multi-mcp setup
"""
