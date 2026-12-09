# Деплой DOMIO на Oracle Cloud (домен domio.rest)

Схема: один сервер Oracle (Ubuntu, ARM), Docker Compose, Caddy выдаёт HTTPS.
`https://domio.rest` — сайт, `https://domio.rest/api/v1` — API.

## 0. Миграции должны быть в репозитории (один раз, на вашем Mac)

На сервере миграции только применяются (`migrate`), а не создаются. Поэтому их нужно
сгенерировать и закоммитить:

```
docker compose up -d db redis
docker compose run --rm backend python manage.py makemigrations
```

Файлы появятся в `backend/apps/*/migrations/`. Закоммитьте их и отправьте в GitHub:

```
git add backend/apps/*/migrations
git commit -m "Add database migrations"
git push
```

Без этого шага деплой упадёт: таблиц не будет.

## 1. Oracle Cloud

1. Зарегистрируйтесь на oracle.com/cloud/free. Понадобится карта для проверки личности, списаний в рамках Always Free не будет.
2. Compute → Instances → Create instance:
   - Image: Ubuntu 22.04 или 24.04.
   - Shape: Ampere, VM.Standard.A1.Flex, **2 OCPU, 12 GB RAM** (бесплатный лимит сейчас снижен, держимся в нём).
   - Boot volume: 50 GB.
   - Public IPv4 address: включить.
   - SSH key: добавьте свой публичный ключ.
3. Если Oracle пишет, что ARM-ресурсов нет, попробуйте другой Availability Domain или повторите позже.
4. Запишите публичный IP сервера.

Открыть порты 80 и 443:

- Networking → VCN → Security List → Ingress Rules: TCP 80 и TCP 443 с источником `0.0.0.0/0`.

## 2. DNS у регистратора domio.rest

Добавьте запись: тип `A`, имя `@`, значение — публичный IP сервера. TTL можно оставить по умолчанию.
Подождите, пока домен начнёт указывать на сервер (обычно от нескольких минут до часа).
Caddy получает сертификат только после этого.

## 3. Подготовка сервера

Подключитесь по SSH: `ssh ubuntu@<IP>`.

Ubuntu на Oracle по умолчанию блокирует порты через iptables, поэтому откройте 80 и 443 и на самом сервере:

```
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo apt-get update && sudo apt-get install -y iptables-persistent
sudo netfilter-persistent save
```

Установите Docker:

```
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
```

Выйдите из SSH и зайдите снова, чтобы группа применилась.

## 4. Код и настройки

```
git clone https://github.com/<ваш-аккаунт>/<репозиторий>.git domio
cd domio
cp .env.prod.example .env
```

Заполните `.env`. Сгенерируйте секреты:

```
openssl rand -base64 50    # для DJANGO_SECRET_KEY
openssl rand -base64 32    # для POSTGRES_PASSWORD
```

Никогда не коммитьте `.env`.

## 5. Запуск

```
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml logs -f caddy backend
```

Первый запуск собирает образы на сервере, это может занять 5–15 минут. Сайт откроется по `https://domio.rest`.

## 6. Администратор

1. Зарегистрируйтесь на сайте обычным способом.
2. Выдайте себе роль администратора:

```
docker compose -f docker-compose.prod.yml exec backend python manage.py make_admin ваш@email
```

Тестовые аккаунты `seed_dev` на продакшене не создаются, их не нужно.

## 7. Резервные копии

Ежедневно через cron (`crontab -e`):

```
0 3 * * * cd /home/ubuntu/domio && ./deploy/backup.sh >> /home/ubuntu/backup.log 2>&1
```

Копии лежат в `~/backups`. Скачивайте их на свой компьютер, например:

```
scp -r ubuntu@<IP>:~/backups ./domio-backups
```

Бесплатный сервер может быть остановлен при превышении лимитов, поэтому копии должны жить вне сервера.

## 8. Обновление

```
cd domio
git pull
docker compose -f docker-compose.prod.yml up -d --build
```

## Что проверить после запуска

- Открывается ли `https://domio.rest`, и есть ли замок HTTPS.
- Регистрация, вход, выход.
- Загрузка фото объявления и документа: файлы должны открываться по ссылке.
- Логи без ошибок: `docker compose -f docker-compose.prod.yml logs backend celery`.
