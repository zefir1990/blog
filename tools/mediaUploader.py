#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import mimetypes
import os
import sys

from blogApi import (
    BlogApiError,
    RustyBloggerClient,
    configured_editor_key,
    configured_site_url,
    load_environment_file,
    media_public_url,
    repository_directory,
    validate_media_name,
)

LOCAL_MEDIA_DIRECTORY = os.path.join(".", "media")


def resolve_local_path(raw_media: str) -> str:
    if os.path.isabs(raw_media) or os.path.isfile(raw_media):
        return raw_media
    return os.path.join(LOCAL_MEDIA_DIRECTORY, raw_media)


def read_media_content(local_path: str) -> bytes:
    if not os.path.isfile(local_path):
        raise BlogApiError(f"media file was not found: {local_path}")
    with open(local_path, "rb") as file:
        return file.read()


def guess_content_type(name: str) -> str:
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload or delete RustyBlogger media files.")
    parser.add_argument("media", help="Media file path, relative to ./media or absolute")
    parser.add_argument("--override", action="store_true", help="Replace an existing media file")
    parser.add_argument("--delete", action="store_true", help="Delete the media file from the server")
    args = parser.parse_args()

    load_environment_file(repository_directory())

    try:
        name = validate_media_name(os.path.basename(args.media))
        client = RustyBloggerClient(configured_site_url(), configured_editor_key())
        public_url = media_public_url(name, client.site_url)
        if args.delete:
            client.delete_media(name)
            print(f"Deleted: {public_url}")
            return 0
        if client.media_exists(name) and not args.override:
            print(f"Already present: {public_url}")
            return 0
        content = read_media_content(resolve_local_path(args.media))
        client.upload_media(name, content, guess_content_type(name))
        print(f"Uploaded: {public_url}")
    except (BlogApiError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
