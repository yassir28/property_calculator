# build context is ./backend (so this Dockerfile can also COPY ../packages)
FROM php:8.3-cli

RUN apt-get update && apt-get install -y unzip git libzip-dev libcurl4-openssl-dev \
    && docker-php-ext-install curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=composer:2 /usr/bin/composer /usr/bin/composer

WORKDIR /app
COPY . /app

WORKDIR /app/core
RUN composer install --no-interaction --no-security-blocking --optimize-autoloader \
    && cp -n .env.example .env

EXPOSE 8000
CMD php artisan key:generate --force \
    && php artisan serve --host=0.0.0.0 --port=8000
