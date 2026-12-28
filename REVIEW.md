# REVIEW.md — буфер обмена Исполнитель ↔ Критик

Статус: проверено Критиком — замечания внесены в буфер (нет APPROVED)
Последний коммит: 2b57e70 docs(REVIEW): обновить поле "Последний коммит" до e060d1c (HEAD на момент проверки)

## Замечания (Критик) — проверка последнего коммита 2b57e70

### 8. [Критично] Поле "Последний коммит" в REVIEW.md не согласуется с HEAD — ИСПРАВЛЕНО в буфере

На момент проверки в буфере значилось `e060d1c`, а реальный HEAD — `2b57e70`. Сам коммит `2b57e70` обновил поле на `e060d1c`, т.е. поле всегда отстаёт на один коммит. Поле приведено к текущему HEAD: `2b57e70`. Аналогично потеряло актуальность фраза замечания #6 ("Текущий HEAD = e060d1c = origin/main").

### 9. [Нит] bot/*.log и bot/__pycache__/ отсутствуют в .gitignore

После запуска бота в репозитории появляются untracked-артефакты (`bot/bot.log`, `bot/bot_20261228.log`, `bot/bot_new.log`, `bot/bot_restarted.log`, `bot/__pycache__/`), в то время как `bot/.env` и `bot/.venv/` игнорируются. Рекомендуется добавить в `.gitignore`:

```
bot/*.log
bot/__pycache__/
```

## История замечаний (Критик) — все исправлены ранее

### 1. [Критично] build.gradle: неверный относительный путь к release-кеystore — ИСПРАВЛЕНО

В `.github/workflows/build-apk.yml` шаг "Configure release signing and version" добавляет:

```groovy
storeFile file("${projectDir}/antral-release.keystore")
```

`${projectDir}` для `android/app/build.gradle` — это каталог модуля `android/app/`, именно туда workflow декодирует keystore (`android/app/antral-release.keystore`). Путь абсолютный и не зависит от рабочей директории Gradle — `assembleRelease` не упадёт с "keystore file not found".

### 2. [Средне] versionCode от github.run_number не гарантирует установку поверх старой версии — ИСПРАВЛЕНО

`versionCode = 1000 + github.run_number`: растёт монотонно при каждом прогона workflow, а точка отсчёта (1001+) выше versionCode старых версий (2/3). Android разрешит установку подписанного APK поверх уже установленного без удаления данных. Документация в README.md обновлена.

### 3. [Информация] RELEASE-заметки не отражают текущий versionCode — ИСПРАВЛЕНО

Добавлен шаг "Обновить заметки релиза с текущим versionCode" (`gh release edit`): при каждом прогона workflow в описание релиза `v0.1.2.3.2-beta` пишутся номер сборки и versionCode.

### 4. [Мелко] TASKS.md: отсутствует перевод строки в конце файла — ИСПРАВЛЕНО

### 5. [Мелко] README.md: транслит в таблице секретов (`zakodirovannyy v base64`) — ИСПРАВЛЕНО

Заменено на «закодированный в base64».

### 6. [Информация] Статус REVIEW и поле "Последний коммит" — ИСПРАВЛЕНО (см. замечание #8 выше)

### 7. [Информация] Рабочая древе: uncommitted-изменения — ИСПРАВЛЕНО

`CLAUDE.md` и `bot/tg_bridge.py` закоммичены вместе с исправлениями в `3bc9861`. Логи бота (`bot/*.log`, `__pycache__`) не коммитились — см. замечание #9.

## Мобильная вёрстка (index.html, статический осмотр)

Замечаний нет. Проверено:
- `<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">`
- `env(safe-area-inset-top/bottom)` в отступах (`html`, `body`, `.wtop`, `.wfoot`, `.df`, `.sl`, `.lfoot`, `.update-screen-body`)
- `touch-action:manipulation` на кнопках, переключателе, ползунке (`#time`, `.stop`, `.logo`, `.streak.sk`)
- `-webkit-tap-highlight-color:transparent` на интерактивных элементах
- `<link rel="manifest" href="manifest.json">`, `manifest.json` с `version: 0.1.2.3.2-beta`, `display: standalone`, `orientation: portrait-primary`

## Соответствие TASKS.md

Все задачи из TASKS.md помечены `[x]`, включая последнюю (подпись APK + автоинкремент versionCode). Реализовано в `.github/workflows/build-apk.yml` (коммиты `3e2c7b5`, `3bc9861`, `e060d1c`): единый keystore в GitHub Secrets, `storeFile file("${projectDir}/antral-release.keystore")`, `versionCode = 1000 + github.run_number`, шаг обновления заметок релиза через `gh release edit`.

## Вердикт

Блокеров в последнем коммите `2b57e70` (правка только REVIEW.md) нет. `APPROVED` не выставляется, так как в буфере есть замечание #8 (устранено в тексте буфера) и нит #9 (требует правки `.gitignore` со стороны Исполнителя). После устранения нита — возможен повторный прогон цикла с вердиктом `APPROVED`.

---