if [ -z "$1" ]; then
    echo "Error: No filename provided."
    echo "Usage: ./uploadMedia.sh <filename> [--override] [--delete]"
    exit 1
fi

PYTHONIOENCODING=utf-8 python3 ./tools/mediaUploader.py "$@"
