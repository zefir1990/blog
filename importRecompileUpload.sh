python3 tools/postImporter.py --post "$1" --output-dir src --lang ru --blog private/wordpress
PYTHONIOENCODING=utf-8 python3 ./compileAndUpload.py "$1"
