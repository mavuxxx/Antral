# Antral

Таймер фокуса в стиле Material 3: сессии работы и перерывов по методу Помодоро, список задач, привязанный к таймеру, цель на день, серия подряд и статистика. Есть фоновый шум и дождь для концентрации, светлая и тёмная темы и четыре акцентных цвета. Подходит для телефона и компьютера.

Однофайловое веб-приложение (HTML + CSS + JS), данные хранятся в `localStorage`.

## 🔗 Ссылки

- **Веб-версия (GitHub Pages):** https://mavuxxx.github.io/Antral/
- **APK для Android:** https://github.com/mavuxxx/Antral/releases/latest (файл `Antral.apk`)
- **Все релизы:** https://github.com/mavuxxx/Antral/releases

## Возможности

- **Таймер фокуса** — сессии работы/перерыва, визуальный круглый индикатор, звуковой сигнал и вибрация по завершении
- **Задачи** — привязка задачи к таймеру, учёт потраченного времени, оценка объёма задачи, фильтры и сортировка
- **Цель на день** — количество сессий фокуса, прогресс-бар и отсчёт до цели
- **Серия и рекорд** — счётчик этапов подряд с анимацией при обновлении рекорда
- **Статистика** — сессии и минуты фокуса по дням, экспорт в CSV
- **Фоновый звук** — тишина / белый шум / дождь
- **Темы и акценты** — светлая, тёмная, системная тема; 4 акцентных цвета (фиолетовый, бирюзовый, оранжевый, синий)
- **PWA** — `manifest.json` и сервис-воркер для установки и работы офлайн
- **Проверка обновлений** — через GitHub Releases API репозитория `mavuxxx/Antral`
- **Сборка APK** — автоматическая через GitHub Actions (Capacitor + Android SDK на ubuntu-latest)

## Как использовать

### Веб-версия
Откройте https://mavuxxx.github.io/Antral/ в любом современном браузере. Ничего устанавливать не нужно.

Или откройте `Antral v0.1.2.1-beta.html` локально — всё работает из одного файла.

### PWA
Для установки как приложения используйте «Установить приложение» в браузере (Chrome/Edge на Android, «На экран «Домой»» в Safari на iOS).

### APK для Android
Скачайте `Antral.apk` из [раздела Releases](https://github.com/mavuxxx/Antral/releases) и установите на устройстве. Требуется Android 5.0+.

## Проверка обновлений

Приложение проверяет новые релизы через GitHub API:

```
https://api.github.com/repos/mavuxxx/Antral/releases/latest
```

Если вышедшая версия новее текущей (`0.1.2.3.2-beta`), отображается сообщение о доступном обновлении.

## Технологии

- HTML5, CSS3 (Material 3 анимации, CSS-переменные, `@media prefers-color-scheme`)
- Vanilla JavaScript (без зависимостей)
- `localStorage` для хранения данных
- GitHub Releases API для проверки обновлений
- Service Worker + Web App Manifest для PWA
- Capacitor для сборки Android APK
- GitHub Actions для облачной сборки APK
- GitHub Pages для хостинга веб-версии

## Структура репозитория

```
Antral v0.1.2.1-beta.html  # основное приложение (однофайловое)
index.html                  # копия для GitHub Pages
manifest.json               # PWA манифест
sw.js                       # сервис-воркер для офлайна
icon-192.png                # иконка PWA 192×192
icon-512.png                # иконка PWA 512×512
CLAUDE.md                   # информация о пользователе и проекте
README.md                   # этот файл
.github/workflows/build-apk.yml  # workflow сборки Android APK
```

## Разработка

Приложение состоит из одного HTML-файла. Всё оформление — в `<style>`, логика — в `<script>` в конце файла. Ключевые функции:

- `theme()` — переключение светлой/тёмной темы и акцентного цвета
- `draw()` / `ui()` — отрисовка таймера и интерфейса
- `start()` / `pause()` / `finish()` — управление сессией фокуса
- `renderTasks()` — отрисовка списка задач
- `parseVersion()` / `isNewer()` — сравнение версий для проверки обновлений
- `save()` — сохранение состояния в `localStorage` под ключом `focus2`

## Сборка APK

APK собирается автоматически при пуше в ветку `main` через GitHub Actions (`.github/workflows/build-apk.yml`):

1. Устанавливаются Node.js 20 и Java 21
2. Устанавливается Capacitor с Android платформой
3. Веб-ресурсы копируются в Android проект
4. Собирается подписанный release APK через Gradle (кеystore из GitHub Secrets)
5. Подпись APK проверяется `jarsigner`
6. APK загружается в GitHub Release `v0.1.2.3.2-beta`

При каждом запуске workflow `versionCode` вычисляется как `1000 + github.run_number` (автоинкремент, точка отсчёта выше versionCode старых версий), поэтому новые версии `Antral.apk` устанавливаются поверх предыдущих на Android без удаления данных. Пакет `com.mavuxxx.antral` и сертификат подписи между версиями не меняются.

## Подпись APK и необходимые секреты GitHub

Для бесшовного обновления APK на Android все сборки должны подписываться **одним и тем же сертификатом**, а `versionCode` должен расти с каждой сборкой. Workflow `.github/workflows/build-apk.yml` использует:

| Секрет в GitHub | Назначение |
|-----------------|------------|
| `ANDROID_KEYSTORE_BASE64` | Release-кеystore, zakodirovannyy v base64 (закодирован в base64: `base64 -w0 antral-release.keystore`) |
| `ANDROID_KEYSTORE_PASSWORD` | Пароль хранилища ключей |
| `ANDROID_KEY_ALIAS` | Псевдоним ключа (по умолчанию `antral`) |
| `ANDROID_KEY_PASSWORD` | Пароль приватного ключа |

Добавьте секреты в **Settings → Secrets and variables → Actions** репозитория `mavuxxx/Antral` перед первым запуском подписанной сборки.

Сгенерировать новый keystore:

```bash
keytool -genkeypair -v \
  -keystore antral-release.keystore \
  -alias antral \
  -keyalg RSA -keysize 2048 -validity 10000
base64 -w0 antral-release.keystore
```

Храните `antral-release.keystore` в безопасном месте — тот же сертификат потребуется для подписи **всех** будущих обновлений APK, иначе Android не позволит установить новую версию поверх старой.

## Лицензия

Личный проект. Используйте freely.

---

Antral v0.1.2.3.2-beta · [GitHub Releases](https://github.com/mavuxxx/Antral/releases)
