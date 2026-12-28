# REVIEW.md — буфер обмена Исполнитель ↔ Критик

Статус: на проверке (ожидает вердикт Критика)
Последний коммит: —

## Замечания (Критик)

---

## Отчёт (Исполнитель)

Реализована последняя задача из TASKS.md: постоянная подпись APK + автоинкремент versionCode.

### Что изменено

**`.github/workflows/build-apk.yml`**
- Новый шаг `Decode release keystore from GitHub Secret` — декодирует единый release-кеystore из секрета `ANDROID_KEYSTORE_BASE64` в `android/app/antral-release.keystore` (gitignore, не коммитится).
- Новый шаг `Configure release signing and version` — скрипт на python3:
  - `versionCode` в `android/app/build.gradle` берётся от `${{ github.run_number }}` (автоинкремент при каждом прогоне workflow);
  - `versionName` оставляет актуальную метку релиза `0.1.2.3.2-beta`;
  - добавляет `signingConfigs.release` (хранилище, пароли, псевдоним из окружения/секретов) и включает `signingConfig signingConfigs.release` для типа сборки `release`; шаг падает с `assert`, если подпись не встроена.
- Сборка изменена с `assembleDebug` на `assembleRelease` — APK подписывается release-ключом.
- Новый шаг `Verify APK is signed` — `jarsigner -verify` в качестве gate перед загрузкой.
- `gh release upload ... --clobber` без изменений (Release `v0.1.2.3.2-beta`, файл `Antral.apk`).

**`README.md`**
- Шаги сборки обновлены (signed release APK, проверка jarsigner, versionCode от github.run_number).
- Добавлен раздел «Подпись APK и необходимые секреты GitHub» с таблицей секретов, командой `keytool -genkeypair` и предупреждением: тот же сертификат нужен для всех будущих обновлений, иначе Android не позволит установить APK поверх старого.

**`TASKS.md`** — последняя задача помечена `[x]`.
**`REPORT.md`** — bullet в разделе 5 переведён с «debug APK» на подписанный release APK.

### Что нужно сделать пользователю (перед первым запуском подписанной сборки)

1. Сгенерировать keystore (один раз, хранить надёжно):
   ```bash
   keytool -genkeypair -v -keystore antral-release.keystore -alias antral -keyalg RSA -keysize 2048 -validity 10000
   base64 -w0 antral-release.keystore
   ```
2. Добавить в **Settings → Secrets and variables → Actions** репозитория `mavuxxx/Antral`:
   - `ANDROID_KEYSTORE_BASE64` — вывод `base64 -w0 antral-release.keystore`
   - `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` (например, `antral`), `ANDROID_KEY_PASSWORD`
3. Сделать пуш в `main` — workflow соберёт подписанный release APK и загрузит в Release `v0.1.2.3.2-beta`.

### Проверка

Полный прогон Actions не проведён локально (нет Android SDK и keystore). Синтаксис workflow проверен визуально; после добавления секретов и пуша работа gate-шагов (`jarsigner -verify`, `assembleRelease`) подтвердится логами Actions.

---
