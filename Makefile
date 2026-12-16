prepare:
    cp db.env.example db.env
	echo "root123" > MYSQL_ROOT_PASSWORD_FILE

validate:
	docker compose config --quiet

smoke:
	docker compose up -d --build --wait
	curl -f http://localhost:8080/api/health

clean:
	docker compose down -v
	rm -f db.env MYSQL_ROOT_PASSWORD_FILE