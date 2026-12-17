# Importing your LinkedIn profile

The site can fill your experience, education, skills, certifications, headline and summary from LinkedIn. LinkedIn
has no API for reading your own profile, and copying it off the website breaks LinkedIn's terms, so this uses
the copy of your data that LinkedIn lets you download.

## 1. Ask LinkedIn for your data

1. On LinkedIn, open **Me → Settings & Privacy → Data privacy → Get a copy of your data**
   ([direct link](https://www.linkedin.com/mypreferences/d/download-my-data)).
2. Choose **Want something in particular?** and tick **Profile**, **Positions**, **Education**, **Skills** and
   **Certifications**. (The full archive works too; it just takes up to a day longer.)
3. Select **Request archive** and confirm with your password.
4. LinkedIn emails you when it's ready, usually within about 10 minutes for the smaller export. Download the
   `.zip` from the link in that email. Don't unzip it.

## 2. Import it

1. Sign in to the admin (`/admin/`) and open **Import**.
2. Choose the zip. The site reads it and shows what would change, item by item. Nothing is saved yet.
3. Check the list, then select **Import**.

Only these are read: your name, headline, summary and area from Profile, and the Positions, Education, Skills
and Certifications files. The address, birth date, phone numbers and email in the Profile file are never read,
and nothing else in the zip is opened. The zip itself isn't kept.

Where things go:

| LinkedIn | On the site |
| --- | --- |
| First and last name, Headline, Summary, Geo Location | Profile: name, pitch, About, location |
| Each position | Experience: company, title, location, dates. Bulleted lines in its description become the "wins"; the rest is the summary. |
| Each school | Education: school, degree, dates, notes and activities |
| Skills | Skills: a "More skills" group, holding the ones none of your own groups list yet |
| Each certification | Education and certifications: name, issuer, dates and the credential link |

After importing, polish the wording in the admin as you like: LinkedIn text is often written for a different
reader than a portfolio.

## 3. Importing again later

Request a new export whenever your LinkedIn changes, and import it the same way. Your edits are safe:

- **Added**: positions, schools and certifications that are new on LinkedIn.
- **Updated**: fields you haven't touched since the last import take LinkedIn's new text.
- **Kept (yours)**: fields you changed on the site stay as they are. The preview lists them; tick **Replace my
  edits with LinkedIn's text** only if you want LinkedIn's version instead.
- **Left deleted**: something you deleted from the site after importing it isn't added back.
- **Unchanged**: nothing to do.

A job, school or certification you typed in yourself before the first import is matched by company and title
(school; certification name), so it isn't added twice; where its text differs from LinkedIn's, yours is kept.

## Troubleshooting

- **"That isn't a zip file"**: upload the `.zip` from LinkedIn's email as it is. Some computers unzip downloads
  on their own; if yours did, re-download it, or zip the folder back up.
- **"No Profile, Positions, Education, Skills or Certifications file"**: the export was for other data (only
  connections, say). Request it again with those boxes ticked.
- **A date is blank**: LinkedIn sometimes leaves out dates; type them on the item's page (as `2021-01` or `2021`).
