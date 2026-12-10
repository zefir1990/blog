# blog

DemensDeum blog sources and publishing tools for [RustyBlogger](https://zefir1990.space).

## Publish a post

```bash
PYTHONIOENCODING=utf-8 python3 compileAndUpload.py <post-slug>
```

The post is compiled from `src/<post-slug>.txt` and uploaded through the RustyBlogger posts CRUD API.

## Publish media

```bash
PYTHONIOENCODING=utf-8 python3 tools/mediaUploader.py <filename> [--override] [--delete]
```

Media is referenced in posts as `/media/<filename>`. The uploader sends the file from `media/<filename>` to
`PUT /api/media/<filename>` and prints the public URL. Without `--override` an existing file is left untouched;
`--delete` removes the file from the server.

Only direct children of the server media directory are managed. Media names cannot contain slashes, `..`, or the
characters `:*?"<>|`, and uploads are limited to 128 MB.

## Configuration

Set this value in `.env`:

```dotenv
RUSTY_BLOGGER_SITES=[{"site": "https://zefir1990.space", "editorKey": "your_editor_key", "mediaBaseUrl": "/media"}]
```

`RUSTY_BLOGGER_SITES` is a JSON array of sites. Posts and media are published to every listed site.
`editorKey` is required for post and media writes and is sent in the
`rusty-blogger-post-editor-key` header. The server must list it in its own `RUSTYBLOGGER_POST_EDITOR_KEYS`
environment variable. `mediaBaseUrl` defaults to `/media`. `tools/compiler.py` reads translator credentials
from `AZURE_TRANSLATOR_KEY` and `AZURE_TRANSLATOR_REGION` in the process environment.

## API

| Request | Purpose |
| --- | --- |
| `GET /api/posts/{slug}?lang={code}` | Read a post variant |
| `POST /api/posts` | Create a post variant |
| `PUT /api/posts/{slug}` | Update a post variant |
| `DELETE /api/posts/{slug}?lang={code}` | Delete a post variant |
| `GET /api/media` | List the media root |
| `GET /api/media/{name}` | Read or check a media entry |
| `PUT /api/media/{name}` | Upload raw file bytes |
| `POST /api/media/{name}` | Create a directory |
| `PATCH /api/media/{name}` | Rename or move an entry |
| `DELETE /api/media/{name}?recursive=true` | Delete a media entry |

Posts are managed by `tools/uploader.py` through `compileAndUpload.py`; media is managed by
`tools/mediaUploader.py` through `uploadMedia.sh`. Both share `tools/blogApi.py`.

`tools/postImporter.py` and `convertPostsFromPost.sh` are legacy WordPress import helpers and are not used for
RustyBlogger publishing.
