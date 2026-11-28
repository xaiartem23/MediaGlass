# Media Glass

Современный десктопный загрузчик видео и музыки для Windows в стиле **Liquid Glass**. Позволяет скачивать контент без ключей API и сложных настроек.

## Возможности

- **Поддерживаемые площадки:** YouTube, VK Видео, TikTok, SoundCloud и сотни других сайтов на базе `yt-dlp`.
- **Гибкий выбор качества:** от `240p` до `1080p` и `Максимум (4K)` со звуком в формате `.mp4`.
- **Режим музыки:** отдельная кнопка для скачивания и автоматической конвертации аудио в чистый `.mp3` (192 кбит/с).
- **Умный интерфейс:**
  - Автоподстановка ссылки из буфера обмена при клике на поле ввода.
  - Запуск загрузки по нажатию `Enter` и мгновенная отмена.
  - Отображение скорости загрузки, точного веса файла, качества и оставшегося времени.
  - Проверка дубликатов (предупреждает, если файл уже скачан в выбранную папку).
  - Сохранение выбранной папки, режима качества и темы между запусками.

---

## Установка и запуск

### Вариант 1: Готовый `.exe` (без установки Python)
1. Перейдите в раздел **[Releases](../../releases)** справа на странице репозитория.
2. Скачайте последний файл **`MediaGlass.exe`**.
3. Запустите программу (всё необходимое — `yt-dlp`, `FFmpeg` и `Deno` — уже вшито внутрь).

### Вариант 2: Запуск из исходного кода
1. Установите Python 3.10+ и зависимости:
   ```bash
   pip install -r requirements.txt
   ```
2. Для корректной склейки видео `1080p/4K` и обхода защиты YouTube поместите в папку со скриптом портативные файлы **`ffmpeg.exe`** ([скачать здесь]([https://github.com](https://release-assets.githubusercontent.com/github-production-release-asset/292087234/f13a4ea9-517e-4f0e-9e09-60734d39289e?sp=r&sv=2018-11-09&sr=b&spr=https&se=2026-11-28T19%3A32%3A13Z&rscd=attachment%3B+filename%3Dffmpeg-master-latest-win64-gpl.zip&rsct=application%2Foctet-stream&skoid=96c2d410-5711-43a1-aedd-ab1947aa7ab0&sktid=398a6654-997b-47e9-b12b-9515b896b4de&skt=2026-11-28T18%3A31%3A39Z&ske=2026-11-28T19%3A32%3A13Z&sks=b&skv=2018-11-09&sig=uPJgAt7b0%2Bped0LwRy9t9dyjNwHFN48b9uUBiH04XKY%3D&jwt=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJnaXRodWIuY29tIiwiYXVkIjoicmVsZWFzZS1hc3NldHMuZ2l0aHVidXNlcmNvbnRlbnQuY29tIiwia2V5Ijoia2V5MSIsImV4cCI6MTc5NTg5NDI5OSwibmJmIjoxNzk1ODkwNjk5LCJwYXRoIjoicmVsZWFzZWFzc2V0cHJvZHVjdGlvbi5ibG9iLmNvcmUud2luZG93cy5uZXQifQ.pKh4qYeB6pcrNynf_ik_VIAPHLSPts0PtGOx3URF4KY&response-content-disposition=attachment%3B%20filename%3Dffmpeg-master-latest-win64-gpl.zip&response-content-type=application%2Foctet-stream))) и **`deno.exe`** ([скачать здесь]([https://github.com](https://release-assets.githubusercontent.com/github-production-release-asset/133442384/4fa0823b-6bb5-4715-b313-b6dccac10630?sp=r&sv=2018-11-09&sr=b&spr=https&se=2026-11-28T19%3A37%3A21Z&rscd=attachment%3B+filename%3Ddeno-x86_64-pc-windows-msvc.zip&rsct=application%2Foctet-stream&skoid=96c2d410-5711-43a1-aedd-ab1947aa7ab0&sktid=398a6654-997b-47e9-b12b-9515b896b4de&skt=2026-11-28T18%3A36%3A56Z&ske=2026-11-28T19%3A37%3A21Z&sks=b&skv=2018-11-09&sig=ewI9ZicfgyvXKY0QE7JMDnwFIjlBpXpEzISX0k7dYPU%3D&jwt=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJnaXRodWIuY29tIiwiYXVkIjoicmVsZWFzZS1hc3NldHMuZ2l0aHVidXNlcmNvbnRlbnQuY29tIiwia2V5Ijoia2V5MSIsImV4cCI6MTc5NTg5MzI4MywibmJmIjoxNzk1ODkxNDgzLCJwYXRoIjoicmVsZWFzZWFzc2V0cHJvZHVjdGlvbi5ibG9iLmNvcmUud2luZG93cy5uZXQifQ.isKRWbWpepkswRQyfJ60gMgHJz9oCBNn-lJzhMbmv08&response-content-disposition=attachment%3B%20filename%3Ddeno-x86_64-pc-windows-msvc.zip&response-content-type=application%2Foctet-stream))).
3. Запустите приложение:
   ```bash
   python mediaglass.py
   ```

---

## Важная информация для пользователей из РФ

Для стабильного скачивания с **YouTube** и **SoundCloud** в России требуется системный обход сетевых ограничений:

1. Рекомендуется использовать **[zapret-discord-youtube](https://github.com/Flowseal/zapret-discord-youtube)** (запустите от имени администратора подходящий `.bat`-пресет для вашего провайдера).
2. **Чтобы работал SoundCloud:** откройте в папке `zapret` файл со списком доменов (`lists\list-general.txt` или `lists\list-general-user.txt`) и добавьте в конец с новой строки:
   ```text
   soundcloud.com
   sndcdn.com
   ```
   После сохранения перезапустите `zapret`.
3. **VK Видео** работает напрямую без дополнительных утилит.

---

## Использованные технологии и инструменты

- **[FFmpeg](https://ffmpeg.org)** — склейка видео- и аудиодорожек высокого разрешения, конвертация в MP3.
- **[Deno](https://deno.com)** — локальное выполнение JS-подписей для обхода ограничений YouTube (`HTTP 403`).
- **AI (Искусственный интеллект)** — использовался как ассистент при проектировании архитектуры, стилизации интерфейса и отладке сетевых ошибок.
