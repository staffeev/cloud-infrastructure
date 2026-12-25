#!/usr/bin/env bash

OUTPUT="merged.md"

# Удаляем предыдущий результат
rm -f "$OUTPUT"

# Ищем все файлы, кроме исключённых директорий и самого результата
find . \
    \( -type d \( \
        -name ".git" -o \
        -name "node_modules" -o \
        -name ".venv" -o \
        -name "venv" -o \
        -name "__pycache__" \
    \) -prune \) -o \
    \( -type f ! -name "$OUTPUT" -print0 \) |
while IFS= read -r -d '' file; do

    # Относительный путь
    relative_path="${file#./}"

    {
        echo "### $relative_path"
        echo
        echo '```text'
        cat "$file"
        echo
        echo '```'
        echo
        echo '---'
        echo
    } >> "$OUTPUT"

done

echo "Готово!"
echo "Файл: $(pwd)/$OUTPUT"
echo "Размер: $(du -h "$OUTPUT" | cut -f1)"
