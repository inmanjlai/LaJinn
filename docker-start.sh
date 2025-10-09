#!/bin/bash

# Yu-Gi-Oh API Docker Management Script

case "$1" in
  start)
    echo "Starting Yu-Gi-Oh API..."
    docker-compose up -d
    echo "API started! Access at http://localhost:8000"
    ;;
  stop)
    echo "Stopping Yu-Gi-Oh API..."
    docker-compose down
    echo "API stopped."
    ;;
  restart)
    echo "Restarting Yu-Gi-Oh API..."
    docker-compose restart
    echo "API restarted!"
    ;;
  rebuild)
    echo "Rebuilding and restarting Yu-Gi-Oh API..."
    docker-compose up -d --build
    echo "API rebuilt and started!"
    ;;
  logs)
    docker-compose logs -f --tail=100
    ;;
  update-cards)
    echo "Updating card database..."
    docker exec yugioh-backend python update_cards.py
    ;;
  shell)
    echo "Opening shell in container..."
    docker exec -it yugioh-backend /bin/bash
    ;;
  status)
    docker-compose ps
    ;;
  *)
    echo "Yu-Gi-Oh API Docker Manager"
    echo ""
    echo "Usage: $0 {start|stop|restart|rebuild|logs|update-cards|shell|status}"
    echo ""
    echo "Commands:"
    echo "  start        - Start the API container"
    echo "  stop         - Stop the API container"
    echo "  restart      - Restart the API container"
    echo "  rebuild      - Rebuild and restart the container"
    echo "  logs         - View container logs"
    echo "  update-cards - Run the card update script"
    echo "  shell        - Open a shell in the container"
    echo "  status       - Show container status"
    exit 1
    ;;
esac

exit 0
