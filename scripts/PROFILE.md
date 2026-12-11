# Public profile metrics

`python3 scripts/update_profile.py --write` refreshes the desktop and mobile versions of the activity card and its accessible description in the README. `--check` reports whether refreshing is necessary without writing files.

The workflow runs daily at 09:17 America/Fortaleza (12:17 UTC), on relevant pushes, and on manual dispatch. It uses GitHub's public user-repositories endpoint with complete pagination. Only public, owned, non-fork projects count; the profile repository is excluded. Archived projects count toward totals, but the three recent entries exclude archived and unpushed repositories. Dates use America/Fortaleza.

The activity window covers today and the preceding 364 days in Fortaleza. It counts Bruno's commits on each project's default branch by committer date, and the pull requests and issues he opened by creation date. Each local date counts once toward a streak. The current streak may end yesterday while today is still in progress. The longest streak is limited to this window. Language percentages use the current byte counts across the same projects, grouped into the four largest languages and a remainder when there are more than five.

All API requests and renders must succeed before writing. A provider failure preserves the last valid panels. The workflow commits the responsive SVGs and their README descriptions together using its repository-scoped `GITHUB_TOKEN`.

The SVGs use outlined glyphs so the approved typography does not depend on fonts installed on GitHub or on a reader's computer. `profile-glyphs.json` contains Manrope and Marcellus outlines. The activity card uses only Manrope Regular and Bold. Both fonts are distributed under the SIL Open Font License. See the [Manrope notice](../assets/lex-profile/Manrope-OFL.txt) and the [Marcellus notice](../assets/lex-profile/Marcellus-OFL.txt). Runtime generation uses only Python's standard library.

The activity card combines repository totals, recent pushes, contributions and languages in one image per viewport. Project banners are static assets.
