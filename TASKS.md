# Очередь задач — Antral

## Задачи

- [x] Исправить баг таймера: после 0:00 не перезапускается (хотфикс v0.1.2.3.2-beta)
- [x] Обновить версию до 0.1.2.3.2-beta во всех файлах
- [x] Создать GitHub Release v0.1.2.3.2-beta с APK
- [x] Обновить GitHub Pages (gh-pages)
- [x] Обновить REPORT.md и README.md до v0.1.2.3.2-beta
- [x] Создать систему управления через Telegram-бота (bot/tg_bridge.py)
- [x] Настроить циклы Исполнитель ↔ Критик

- [x] Настрой постоянную подпись APK в .github/workflows/build-apk.yml через единый keystore в GitHub Secrets и автоинкремент versionCode от github.run_number, чтобы новые версии Antral.apk ставились поверх старых на Android без удаления данных.

- [x] Подключи нативные уведомления в шторке Android со звуком и вибрацией при завершении таймера Antral: 1) Установи @capacitor/local-notifications (npm install строго в папке проекта на диске D:) и выполни npx cap sync android; 2) Проверь наличие разрешения android.permission.POST_NOTIFICATIONS и VIBRATE в android/app/src/main/AndroidManifest.xml; 3) В коде приложения (только если Capacitor.isNativePlatform() === true, чтобы не ломать веб-версию GitHub Pages) создай канал уведомлений с высоким приоритетом (importance: 4, vibration: true, звук по умолчанию), запрашивай права LocalNotifications.requestPermissions() при первом старте и отправляй уведомление в шторку при завершении каждого режима (фокус, короткий и длинный перерыв) с понятным текстом на русском; 4) Убедись, что .github/workflows/build-apk.yml корректно ставит зависимости (npm install) перед сборкой APK.