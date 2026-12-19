# kimurascientific.com

The website of Kimura Scientific. A static site served by GitHub Pages from the `main` branch.

Contact is by phone and email only. There is no form. `CNAME` must stay `kimurascientific.com`. DNS is on Cloudflare.

## Blog

`tools/build_blog.py` writes everything under `blog/` and `sitemap.xml`. Do not edit those by hand.
The "Update blog" GitHub Action runs it every hour and commits any change.

Posts come from two places:

- The HeyCatch feed for Know Your Lines. These get the topic "Interview prep". The key is the
  repository secret `HEYCATCH_API_KEY`.
- Files in `posts/`. One HTML file per post, named for its address. The first line is a comment
  with the details, then the body:

```
<!-- {"title": "A title", "topic": "Data science", "date": "2027-01-15", "description": "One sentence."} -->
<p>The post.</p>
```

A post that responds to outside work adds `source_org`, `source_title`, `source_url` and `source_date` to
that first-line comment. The page then links to the original and marks it up for search engines.
`date` is always the day we published. Never backdate it. Pages do not show it. They show the date of
the work being discussed.

Each topic gets its own page at `/blog/topic/<topic>/`.

Preview: `python3 -m http.server 8000`
