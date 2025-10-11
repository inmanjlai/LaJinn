"""
Script to fetch missing Yu-Gi-Oh! cards and images from YGOProDeck API.
Run this script periodically to keep the database and card images up to date.
"""

import asyncio
import aiohttp
import os
import sys
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from db import AsyncSessionLocal, engine
from models import (
    Base, Card, Attribute, Frame, CardType, MonsterType, MonsterSubtype,
    SpellType, TrapType, LinkMarkerDirection, Archetype, Set, Rarity,
    BanStatus, CardArchetype, CardSet, CardLinkMarkerDirection, RelatedCard
)
from typing import Optional, Dict, Any
from datetime import datetime

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')


# YGOProDeck API endpoints
YGOPRODECK_API = "https://db.ygoprodeck.com/api/v7/cardinfo.php?misc=yes"
CARD_IMAGE_BASE_URL = "https://images.ygoprodeck.com/images/cards"


async def get_or_create(session: AsyncSession, model, **kwargs):
    """Get an existing record or create a new one."""
    unique_field = list(kwargs.keys())[0]
    stmt = select(model).where(getattr(model, unique_field) == kwargs[unique_field])
    result = await session.execute(stmt)
    instance = result.scalar_one_or_none()

    if instance:
        return instance

    instance = model(**kwargs)
    session.add(instance)
    await session.flush()
    return instance


async def download_card_image(session: aiohttp.ClientSession, passcode: int, image_dir: str):
    """Download a card image if it doesn't exist."""
    image_path = os.path.join(image_dir, f"{passcode}.jpg")

    # Skip if image already exists
    if os.path.exists(image_path):
        return True

    # Download the image
    image_url = f"{CARD_IMAGE_BASE_URL}/{passcode}.jpg"
    try:
        async with session.get(image_url, timeout=aiohttp.ClientTimeout(total=30)) as response:
            if response.status == 200:
                content = await response.read()
                with open(image_path, 'wb') as f:
                    f.write(content)
                print(f"✓ Downloaded image for card {passcode}")
                return True
            else:
                print(f"✗ Failed to download image for card {passcode}: HTTP {response.status}")
                return False
    except Exception as e:
        print(f"✗ Error downloading image for card {passcode}: {e}")
        return False


async def fetch_all_cards_from_api():
    """Fetch all cards from YGOProDeck API."""
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(YGOPRODECK_API, timeout=aiohttp.ClientTimeout(total=60)) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get('data', [])
                else:
                    print(f"Failed to fetch cards from API: HTTP {response.status}")
                    return []
        except Exception as e:
            print(f"Error fetching cards from API: {e}")
            return []


async def process_card(db: AsyncSession, card_data: Dict[str, Any], http_session: aiohttp.ClientSession, image_dir: str):
    """Process a single card from the API and add it to the database if missing."""

    # Get passcode from card_images
    passcode = None
    if card_data.get('card_images'):
        passcode = card_data.get('card_images')[0].get('id')

    # Check if card already exists by konami_id or passcode
    # Get the actual Konami ID from misc_info, fallback to id (passcode)
    konami_id = card_data.get('id')  # This is the passcode by default
    if card_data.get('misc_info') and len(card_data['misc_info']) > 0:
        konami_id = card_data['misc_info'][0].get('konami_id', card_data.get('id'))

    # First check by konami_id
    stmt = select(Card).where(Card.konami_id == konami_id)
    result = await db.execute(stmt)
    existing_card = result.scalar_one_or_none()

    # If not found and passcode exists, check by passcode
    if not existing_card and passcode:
        stmt = select(Card).where(Card.passcode == passcode)
        result = await db.execute(stmt)
        existing_card = result.scalar_one_or_none()

    if existing_card:
        # Card exists, just check if image needs downloading
        if passcode:
            await download_card_image(http_session, passcode, image_dir)
        return None

    # Card doesn't exist, create it
    try:
        # Get or create card type
        card_type_name = card_data.get('type', 'Unknown')
        card_type = await get_or_create(db, CardType, name=card_type_name)

        # Get or create frame
        frame_name = card_data.get('frameType')
        frame = None
        if frame_name:
            frame = await get_or_create(db, Frame, name=frame_name)

        # Get or create attribute (for monsters)
        attribute = None
        if 'attribute' in card_data:
            attribute = await get_or_create(db, Attribute, name=card_data['attribute'])

        # Get or create monster type and race
        monster_type = None
        monster_subtype = None
        if 'race' in card_data:
            race = card_data['race']
            if 'Monster' in card_type_name:
                monster_type = await get_or_create(db, MonsterType, name=race)

            # Check for monster subtypes in the type field
            type_parts = card_data.get('type', '').split()
            for part in type_parts:
                if part in ['Normal', 'Effect', 'Ritual', 'Fusion', 'Synchro', 'Xyz', 'Pendulum', 'Link', 'Token', 'Tuner', 'Flip', 'Toon', 'Spirit', 'Union', 'Gemini']:
                    monster_subtype = await get_or_create(db, MonsterSubtype, name=part)
                    break

        # Get or create spell/trap types
        spell_type = None
        trap_type = None
        if 'Spell' in card_type_name and 'race' in card_data:
            spell_type = await get_or_create(db, SpellType, name=card_data['race'])
        elif 'Trap' in card_type_name and 'race' in card_data:
            trap_type = await get_or_create(db, TrapType, name=card_data['race'])

        # Get ban statuses
        tcg_ban = None
        ocg_ban = None
        if 'banlist_info' in card_data:
            banlist = card_data['banlist_info']
            if 'ban_tcg' in banlist:
                tcg_ban = await get_or_create(db, BanStatus, status=banlist['ban_tcg'])
            if 'ban_ocg' in banlist:
                ocg_ban = await get_or_create(db, BanStatus, status=banlist['ban_ocg'])

        # Create the card
        new_card = Card(
            konami_id=konami_id,
            passcode=passcode,
            card_type_id=card_type.card_type_id,
            name=card_data.get('name'),
            effect=card_data.get('desc'),
            atk=card_data.get('atk'),
            def_=card_data.get('def'),
            level=card_data.get('level'),
            link_rating=card_data.get('linkval'),
            pendulum_scale=card_data.get('scale'),
            attribute_id=attribute.attribute_id if attribute else None,
            monster_type_id=monster_type.monster_type_id if monster_type else None,
            monster_subtype_id=monster_subtype.monster_subtype_id if monster_subtype else None,
            spell_type_id=spell_type.spell_type_id if spell_type else None,
            trap_type_id=trap_type.trap_type_id if trap_type else None,
            frame_id=frame.frame_id if frame else None,
            tcg_date=card_data.get('misc_info', [{}])[0].get('tcg_date') if card_data.get('misc_info') else None,
            ocg_date=card_data.get('misc_info', [{}])[0].get('ocg_date') if card_data.get('misc_info') else None,
            tcg_ban_status=tcg_ban.ban_status_id if tcg_ban else None,
            ocg_ban_status=ocg_ban.ban_status_id if ocg_ban else None,
            genesys_points=0,
            master_duel_rarity=None
        )

        db.add(new_card)
        await db.flush()

        # Add archetypes
        if 'archetype' in card_data:
            archetype = await get_or_create(db, Archetype, name=card_data['archetype'])
            card_archetype = CardArchetype(
                card_id=new_card.card_id,
                archetype_id=archetype.archetype_id
            )
            db.add(card_archetype)

        # Add link markers
        if 'linkmarkers' in card_data:
            for marker in card_data['linkmarkers']:
                link_marker = await get_or_create(db, LinkMarkerDirection, direction=marker)
                card_link = CardLinkMarkerDirection(
                    card_id=new_card.card_id,
                    link_marker_direction_id=link_marker.link_marker_direction_id
                )
                db.add(card_link)

        # Add card sets
        if 'card_sets' in card_data:
            for set_data in card_data['card_sets']:
                card_set = await get_or_create(db, Set, name=set_data['set_name'], code=set_data['set_code'])
                rarity = await get_or_create(db, Rarity, name=set_data['set_rarity'])
                card_set_entry = CardSet(
                    card_id=new_card.card_id,
                    set_id=card_set.set_id,
                    rarity_id=rarity.rarity_id
                )
                db.add(card_set_entry)

        await db.flush()

        # Download card image
        if passcode:
            await download_card_image(http_session, passcode, image_dir)

        print(f"✓ Added new card: {card_data.get('name')} (ID: {konami_id})")
        return new_card

    except Exception as e:
        print(f"✗ Error processing card {card_data.get('name', 'Unknown')}: {e}")
        await db.rollback()
        return None


async def update_database():
    """Main function to update the database with missing cards."""
    print("Starting Yu-Gi-Oh! card database update...")
    print("=" * 60)

    # Ensure card images directory exists
    image_dir = os.path.join("static", "card_images")
    os.makedirs(image_dir, exist_ok=True)

    # Fetch all cards from API
    print("\nFetching card data from YGOProDeck API...")
    api_cards = await fetch_all_cards_from_api()

    if not api_cards:
        print("No cards fetched from API. Exiting.")
        return

    print(f"✓ Fetched {len(api_cards)} cards from API")

    # Process cards
    print("\nProcessing cards...")
    print("=" * 60)

    async with AsyncSessionLocal() as db:
        async with aiohttp.ClientSession() as http_session:
            new_cards_count = 0

            for i, card_data in enumerate(api_cards, 1):
                if i % 100 == 0:
                    print(f"Progress: {i}/{len(api_cards)} cards processed...")

                result = await process_card(db, card_data, http_session, image_dir)
                if result:
                    new_cards_count += 1

                # Commit every 50 cards to avoid memory issues
                if i % 50 == 0:
                    await db.commit()

            # Final commit
            await db.commit()

    print("=" * 60)
    print(f"\n✓ Database update complete!")
    print(f"  - Total cards in API: {len(api_cards)}")
    print(f"  - New cards added: {new_cards_count}")
    print(f"  - Images downloaded to: {image_dir}")

    # Upload images to R2
    print("\n" + "=" * 60)
    print("Starting upload to Cloudflare R2...")
    print("=" * 60)

    try:
        from upload_to_r2 import upload_images
        upload_images(skip_existing=True, dry_run=False)
    except Exception as e:
        print(f"✗ Error uploading to R2: {e}")
        print("You can manually run upload_to_r2.py later to upload images.")


if __name__ == "__main__":
    asyncio.run(update_database())
