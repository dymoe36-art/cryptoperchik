# Перчики · Халява ИИ

Статический сайт на GitHub Pages + автообновляемый парсер публичного Telegram-канала [`@cryptoperchiki`](https://t.me/cryptoperchiki).

Без API-ключей и без сторонних Python-зависимостей: `parser.py` читает `https://t.me/s/cryptoperchiki` на стандартной библиотеке Python 3, выкидывает повторяющийся подвал и рекламные посты, размечает халяву ИИ по категориям (`API и ключи`, `Лимиты и сбросы`, `Open Source`, `Агенты и код`, `Медиа и генерация`, `Гайды`) и сохраняет `data/posts.json`.

## Как выложить на GitHub Pages

1. Создай новый публичный репозиторий на GitHub и запушь эту папку:
   ```bash
   git init
   git add .
   git commit -m "feat: initial cryptoperchiki ai freebies site"
   git branch -M main
   git remote add origin https://github.com/<ТВОЙ_ЛОГИН>/<РЕПО>.git
   git push -u origin main
   ```
2. Открой **Settings → Pages → Build and deployment**:
   - Source: **Deploy from a branch**
   - Branch: `main`, папка `/ (root)`
3. Открой **Settings → Actions → General → Workflow permissions** и включи **Read and write permissions**, чтобы workflow `.github/workflows/update.yml` мог сам обновлять `data/posts.json` каждые 3 часа (или вручную через кнопку **Run workflow**).

## Локальный запуск

```bash
python3 parser.py --self-test
python3 parser.py --pages 5
python3 -m http.server 8000
```

После этого открой `http://localhost:8000`.
