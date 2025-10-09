# Yu-Gi-Oh! Card Database Update Script

This script (`update_cards.py`) automatically fetches missing cards and card images from the YGOProDeck API and updates your local database.

## Features

- Fetches all cards from the YGOProDeck API
- Adds missing cards to the database
- Downloads missing card images to `static/card_images/`
- Handles duplicates gracefully (skips existing cards)
- Progress tracking with detailed output
- Error handling with automatic rollback

## Requirements

All dependencies are already in your `requirements.txt`:
- `aiohttp` - For async HTTP requests
- `aiosqlite` - For async SQLite operations
- `sqlalchemy` - ORM for database operations
- `fastapi` - (already installed)

## Usage

### Manual Run

Simply run the script from your project directory:

```bash
python update_cards.py
```

### Scheduled Updates (Windows)

To run this script at regular intervals on Windows, you can use Task Scheduler:

1. Open Task Scheduler (search for "Task Scheduler" in Windows)
2. Click "Create Basic Task"
3. Give it a name like "Update Yu-Gi-Oh Cards"
4. Choose your trigger (e.g., "Daily" at 3:00 AM)
5. Action: "Start a program"
6. Program/script: `python`
7. Add arguments: `C:\Users\buggy7\Code\lajinn-backend\update_cards.py`
8. Start in: `C:\Users\buggy7\Code\lajinn-backend`
9. Finish the wizard

### Scheduled Updates (Linux/Mac with cron)

Add this to your crontab (`crontab -e`):

```bash
# Run daily at 3:00 AM
0 3 * * * cd /path/to/lajinn-backend && /path/to/python update_cards.py >> /path/to/logs/update_cards.log 2>&1
```

## What It Does

1. **Fetches Card Data**: Retrieves all cards from `https://db.ygoprodeck.com/api/v7/cardinfo.php`

2. **Processes Each Card**:
   - Checks if the card already exists (by Konami ID or passcode)
   - If it exists, only checks if the image needs downloading
   - If it's new, creates the card with all its data:
     - Basic info (name, effect, ATK, DEF, etc.)
     - Card type, frame, attribute
     - Monster type/subtype
     - Spell/Trap type
     - Link markers
     - Archetypes
     - Sets and rarities
     - Ban list status (TCG/OCG)

3. **Downloads Images**:
   - Downloads card images from `https://images.ygoprodeck.com/images/cards/{passcode}.jpg`
   - Saves to `static/card_images/{passcode}.jpg`
   - Skips if image already exists

4. **Commits Changes**:
   - Commits every 50 cards to avoid memory issues
   - Handles errors with automatic rollback

## Output

The script provides detailed output:

```
Starting Yu-Gi-Oh! card database update...
============================================================

Fetching card data from YGOProDeck API...
✓ Fetched 13956 cards from API

Processing cards...
============================================================
Progress: 100/13956 cards processed...
✓ Downloaded image for card 86120751
✓ Added new card: Aleister the Invoker (ID: 86120751)
...
============================================================

✓ Database update complete!
  - Total cards in API: 13956
  - New cards added: 46
  - Images downloaded to: static\card_images
```

## Troubleshooting

### Unicode Errors on Windows

The script automatically handles Windows console encoding issues. If you still see encoding errors, make sure you're running Python 3.7+.

### Permission Errors

Make sure the script has write permissions for:
- The database file (`yugioh.db`)
- The `static/card_images/` directory

### API Timeout

If the API request times out, the script will report an error and exit. Simply run it again.

### Duplicate Errors

If you see errors about duplicate constraints, the script will automatically rollback the transaction and continue processing other cards. This is normal and indicates that the card already exists in the database.

## Database Schema

The script works with these tables:
- `cards` - Main card data
- `attributes`, `frames`, `card_types` - Card properties
- `monster_types`, `monster_subtypes` - Monster-specific data
- `spell_types`, `trap_types` - Spell/Trap-specific data
- `archetypes` - Archetype information
- `sets`, `rarities` - Set and rarity data
- `link_marker_directions` - Link marker data
- `ban_statuses` - Ban list information

## Notes

- The script is idempotent - running it multiple times is safe
- It only adds missing cards and images
- Cards are identified by Konami ID (primary) or passcode (secondary)
- The YGOProDeck API is free and doesn't require authentication
