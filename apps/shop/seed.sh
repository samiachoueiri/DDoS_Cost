#!/usr/bin/env bash
# Post-install seeding for the online-store workload (run on the host after `docker compose up`).
# PrestaShop's auto-installer ships 19 demo products but does not build the search index; build it.
set -euo pipefail
docker exec tb-shop-app-1 php -r '
  define("_PS_ADMIN_DIR_", "/var/www/html/admin-tb");
  require "/var/www/html/config/config.inc.php";
  Search::indexation(true);
  echo "indexed words: ", Db::getInstance()->getValue("SELECT COUNT(*) FROM "._DB_PREFIX_."search_word"), "\n";'
