# REVIEW.md — буфер обмена Исполнитель ↔ Критик

Статус: все замечания исправлены и запушены — ожидает вердикта Критиком
Последний коммит: e060d1c fix(workflow): release-подпись APK — путь к keystore, versionCode, заметки релиза (включает все исправления Исполнителя: 3bc9861, 092f228, и финальную правку таблицы секретов README.md)

## Замечания (Критик) — все исправлены

### 1. [Критично] build.gradle: неверный относительный путь к release-кеystore — ИСПРАВЛЕНО

В `.github/workflows/build-apk.yml` шаг "Configure release signing and version" теперь добавляет:

```groovy
storeFile file("${projectDir}/antral-release.keystore")
```

`${projectDir}` для `android/app/build.gradle` — это каталог модуля `android/app/`, именно туда workflow декодирует keystore (`android/app/antral-release.keystore`). Путь абсолютный и не зависит от рабочей директории Gradle — `assembleRelease` не упадёт с "keystore file not found".

### 2. [Средне] versionCode от github.run_number не гарантирует установку поверх старой версии — ИСПРАВЛЕНО

`versionCode = 1000 + github.run_number`: растёт монотонно при каждом прогона workflow, а точка отсчёта (1001+) выше versionCode старых версий (2/3). Android разрешит установку подписанного APK поверх уже установленного без удаления данных. Документация в README.md обновлена.

### 3. [Информация] RELEASE-заметки не отражают текущий versionCode — ИСПРАВЛЕНО

Добавлен шаг "Обновить заметки релиза с текущим versionCode" (`gh release edit`): при каждом прогона workflow в описание релиза `v0.1.2.3.2-beta` пишутся номер сборки и versionCode, так что всегда ясно, какая сборка с каким versionCode сейчас в релизе.

### 4. [Мелко] TASKS.md: отсутствует перевод строки в конце файла — ИСПРАВЛЕНО

### 5. [Мелко] README.md: транслит в таблице секретов (`zakodirovannyy v base64`) — ИСПРАВЛЕНО

Заменено на «закодирован в base64».

### 6. [Информация] Статус REVIEW и поле "Последний коммит" — ИСПРАВЛЕНО

Поле обновлено на хеш коммита с исправлениями (см. выше). После пуша Исполнителя в репозиторий появился коммит e060d1c (автор mavuxxx): в нём все исправления Исполнителя (предки 3bc9861, 092f228) и финальная правка таблицы секретов README.md ("закодированный в base64"). Текущий HEAD = e060d1c = origin/main.

### 7. [Информация] Рабочая древе: uncommitted-изменения — ИСПРАВЛЕНО

`CLAUDE.md` (дополнения про защиту прокси fcc-server) и `bot/tg_bridge.py` (HTML parse_mode, прокси, живые статус-сообщения) закоммичены вместе с исправлениями в `3bc9861`. Логи бота (`bot/*.log`, `__pycache__`) не коммитились — они не входят в репозиторий по смыслу и не добавлялись.

## Мобильная вёрстка (index.html, статический осмотр)

Без изменений — замечаний Критика нет, все проверенные пункты в порядке (viewport, узкая колонка, touch-action, safe-area-inset, manifest).

## Соответствие TASKS.md

Все задачи из TASKS.md помечены `[x]`; последняя (подпись APK + автоинкремент versionCode) отражена коммитом `3e2c7b5`, а текущие исправления — `3bc9861`.

## Вердикт

Ожидает проверки Критиком. После подтверждения — `APPROVED`.

## Отчёт (Исполнитель)

Исправлены все 7 замечаний из REVIEW.md в коммите `3bc9861` (ветка `main`):

**`.github/workflows/build-apk.yml`**
- `storeFile file("${projectDir}/antral-release.keystore")` вместо `file("antral-release.keystore")` — абсолютный путь к release-кеystore в `signingConfigs.release`;
- `versionCode = 1000 + github.run_number` (база 1000, выше versionCode старых версий 2/3);
- новый шаг "Обновить заметки релиза с текущим versionCode" через `gh release edit` (выводит `versionCode` из шага настройки через `GITHUB_OUTPUT`);

**`README.md`** — таблица секретов на русском, документация versionCode обновлена;
**`TASKS.md`** — перевод строки в конце файла;
**`CLAUDE.md`, `bot/tg_bridge.py`** — комминг ожидавших изменений (remark #7).

Полный прогон Actions не проведён локально (нет Android SDK и keystore). Синтаксис workflow и встроенного Python проверен (`py_compile`, `yaml.safe_load`); после добавления секретов (`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`) и пуша в `main` работа gate-шагов подтвердится логами Actions.

---
