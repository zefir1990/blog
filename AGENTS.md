Blog posts must be with txt extension in src directory
Blog posts text is extended blog format
To make upload use "PYTHONIOENCODING=utf-8 python3 compileAndUpload.py [blog post filename without txt extension]"
Blog post must be in utf-8
Post category must be software or notes or games
If it is zefir1990 software or a game then category is software or games, otherwise it is notes
Category software is used when it is post about presenting new software
Links must be from new line
Posts in src directory must be in russian language by default
Russian grammar must be correct
Fall24-October10 is format type, this is must not be changed to anything else
Publishing uses the RustyBlogger posts CRUD API; set RUSTY_BLOGGER_SITES in .env as a JSON array of objects with site, editorKey, and mediaBaseUrl
Media files are referenced as /media/<filename>; keep local files in media and upload them with "PYTHONIOENCODING=utf-8 python3 tools/mediaUploader.py <filename>"
Media upload uses the RustyBlogger media CRUD API: PUT /api/media/<filename> uploads raw bytes, GET /api/media/<filename> checks an entry, DELETE /api/media/<filename> removes it, and --override replaces an existing file
Only direct children of the server media directory are managed; media names cannot contain slashes, dot-dot, or the characters :*?"<>|
Media uploads must not exceed 128 MB
Post structure must be:
Format: Fall24-October10
Language: ru
Title: <Title in russian>
Slug: <blog post slug in english>
Categories: software|notes|games
<Post text>

Code block format as is without language specification:
<pre><code>
print("Hello World")
</code></pre>
