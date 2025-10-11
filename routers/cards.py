from fastapi import APIRouter, Query, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
import os

from db import get_db_connection
from utils.syntax_parser import SearchQueryParser
from models import (
    Card, Attribute, Frame, CardType, MonsterType, MonsterSubtype,
    SpellType, TrapType, BanStatus, Archetype, LinkMarkerDirection, CardLinkMarkerDirection,
    CardArchetype, CardSet, Set, Rarity
)
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

field_mappings = {
        'passcode': Card.passcode,
        "konami_id": Card.konami_id,
        'tcg_date': Card.tcg_date,
        'ocg_date': Card.ocg_date,
        "atk": Card.atk,
        "def": Card.def_,
        "level": Card.level,
        "link_rating": Card.link_rating,
        "pendulum_scale": Card.pendulum_scale,
        "genesys_points": Card.genesys_points,
        "master_duel_rarity": Card.master_duel_rarity,
        "attribute": Attribute.name,
        "frame": Frame.name,
        "card_type": CardType.name,
        "monster_type": MonsterType.name,
        "monster_subtype": MonsterSubtype.name,
        "spell_type": SpellType.name,
        "trap_type": TrapType.name,
        "name": Card.name,
        "effect": Card.effect
    }

router = APIRouter(prefix="/cards", tags=["Cards"])


def add_image_url(card, request: Request):
    if card.passcode:
        card.image_url = f"https://cardimages.manjlai.dev/card_images/{card.passcode}.webp"
    else:
        card.image_url = None
    return card

# Initialize parser with field mappings
search_parser = SearchQueryParser(
    field_mappings=field_mappings,
    text_fields=[Card.name, Card.effect],
    relationship_fields={
        "archetype": (CardArchetype, Archetype, "archetype_id", Archetype.name),
        "link_marker": (CardLinkMarkerDirection, LinkMarkerDirection, "link_marker_direction_id", LinkMarkerDirection.direction),
        "set": (CardSet, Set, "set_id", Set.name)
    }
)

@router.get("/sort_options")
async def get_sort_options():
    return {
        "fields": list(field_mappings.keys()),
        "sort_dirs": ["asc", "desc"]
    }


@router.get("/search")
async def search_cards(
        request: Request,
        q: str = Query(None),
        page: int = Query(1),
        limit: int = Query(30),
        db: AsyncSession = Depends(get_db_connection),
        sort_by: str = Query("name"),
        sort_dir: str = Query("asc")
):
    # Build base query
    base_query = select(Card).distinct()

    # Parse query to determine which joins are needed
    parsed = search_parser.parse(q) if q else {'filters': [], 'freetext': []}

    # Add joins only for fields that are being filtered
    join_map = {
        'attribute': (Attribute, Card.attribute_id == Attribute.attribute_id),
        'frame': (Frame, Card.frame_id == Frame.frame_id),
        'card_type': (CardType, Card.card_type_id == CardType.card_type_id),
        'monster_type': (MonsterType, Card.monster_type_id == MonsterType.monster_type_id),
        'monster_subtype': (MonsterSubtype, Card.monster_subtype_id == MonsterSubtype.monster_subtype_id),
        'spell_type': (SpellType, Card.spell_type_id == SpellType.spell_type_id),
        'trap_type': (TrapType, Card.trap_type_id == TrapType.trap_type_id),
        'archetype': [
            (CardArchetype, Card.card_id == CardArchetype.card_id),
            (Archetype, CardArchetype.archetype_id == Archetype.archetype_id)
        ],
        'link_marker': [
            (CardLinkMarkerDirection, Card.card_id == CardLinkMarkerDirection.card_id),
            (LinkMarkerDirection, CardLinkMarkerDirection.link_marker_direction_id == LinkMarkerDirection.link_marker_direction_id)
        ],
        'set': [
            (CardSet, Card.card_id == CardSet.card_id),
            (Set, CardSet.set_id == Set.set_id)
        ]
    }

    joined_tables = set()
    for filter_item in parsed['filters']:
        field = filter_item['field']
        if field in join_map and field not in joined_tables:
            join_info = join_map[field]
            if isinstance(join_info, list):
                # Multiple joins for relationship fields
                for table, condition in join_info:
                    base_query = base_query.outerjoin(table, condition)
            else:
                # Single join for simple fields
                table, condition = join_info
                base_query = base_query.outerjoin(table, condition)
            joined_tables.add(field)

    # Apply search conditions to base query
    filtered_query = search_parser.apply_to_query(base_query, q)

    # Pagination
    offset = (page - 1) * limit

    # Handle sorting
    if sort_by not in field_mappings:
        sort_by = "name"
    try:
        sort_column = field_mappings[sort_by]
    except AttributeError:
        sort_column = Card.name

    if sort_dir.lower() == "desc":
        sort_column = sort_column.desc()
    else:
        sort_column = sort_column.asc()

    # Add join for sorting if needed and not already joined
    sort_join_requirements = {
        'attribute': (Attribute, Card.attribute_id == Attribute.attribute_id),
        'frame': (Frame, Card.frame_id == Frame.frame_id),
        'card_type': (CardType, Card.card_type_id == CardType.card_type_id),
        'monster_type': (MonsterType, Card.monster_type_id == MonsterType.monster_type_id),
        'monster_subtype': (MonsterSubtype, Card.monster_subtype_id == MonsterSubtype.monster_subtype_id),
        'spell_type': (SpellType, Card.spell_type_id == SpellType.spell_type_id),
        'trap_type': (TrapType, Card.trap_type_id == TrapType.trap_type_id),
    }

    if sort_by in sort_join_requirements and sort_by not in joined_tables:
        table, condition = sort_join_requirements[sort_by]
        filtered_query = filtered_query.outerjoin(table, condition)

    # Single query with window function for count + results
    results_query = filtered_query.add_columns(
        func.count().over().label('total_count')
    ).options(
        selectinload(Card.attribute),
        selectinload(Card.frame),
        selectinload(Card.card_type),
        selectinload(Card.monster_type),
        selectinload(Card.monster_subtype),
        selectinload(Card.spell_type),
        selectinload(Card.trap_type),
        selectinload(Card.tcg_ban),
        selectinload(Card.ocg_ban),
        selectinload(Card.archetypes).selectinload(CardArchetype.archetype),
        selectinload(Card.link_markers).selectinload(CardLinkMarkerDirection.link_marker_direction),
        selectinload(Card.sets).selectinload(CardSet.set),
        selectinload(Card.sets).selectinload(CardSet.rarity)
    ).offset(offset).limit(limit).order_by(sort_column)

    result = await db.execute(results_query)
    rows = result.all()

    # Extract total and cards
    total = rows[0].total_count if rows else 0
    cards = [row[0] for row in rows]  # row[0] is the Card object, row.total_count is the count

    # Add image URLs to each card
    cards_with_images = [add_image_url(card, request) for card in cards]

    return {
        "results": cards_with_images,
        "count": len(cards_with_images),
        "total": total,
        "page": page,
        "pages": (total + limit - 1) // limit,
        "sort_by": sort_by,
        "sort_dir": sort_dir,
    }


@router.get("/{passcode}")
async def get_card(passcode: int, request: Request, db: AsyncSession = Depends(get_db_connection)):
    query = (
        select(Card)
        .where(Card.passcode == passcode)
        .options(
            selectinload(Card.attribute),
            selectinload(Card.frame),
            selectinload(Card.card_type),
            selectinload(Card.monster_type),
            selectinload(Card.monster_subtype),
            selectinload(Card.spell_type),
            selectinload(Card.trap_type),
            selectinload(Card.tcg_ban),
            selectinload(Card.ocg_ban),
            selectinload(Card.archetypes).selectinload(CardArchetype.archetype),
            selectinload(Card.link_markers).selectinload(CardLinkMarkerDirection.link_marker_direction),
            selectinload(Card.sets).selectinload(CardSet.set),
            selectinload(Card.sets).selectinload(CardSet.rarity)
        )
    )

    result = await db.execute(query)
    card = result.scalar_one_or_none()

    if not card:
        return {"error": "Card not found"}

    return add_image_url(card, request)
