from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, Integer, DateTime, ForeignKey
from datetime import datetime
from typing import Optional

class Base(DeclarativeBase):
    pass


class Attribute(Base):
    __tablename__ = "attributes"

    attribute_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)

    # Back-reference to cards
    cards: Mapped[list["Card"]] = relationship(back_populates="attribute")


class Frame(Base):
    __tablename__ = "frames"

    frame_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)

    # Back-reference to cards
    cards: Mapped[list["Card"]] = relationship(back_populates="frame")


class CardType(Base):
    __tablename__ = "card_types"

    card_type_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)

    # Back-reference to cards
    cards: Mapped[list["Card"]] = relationship(back_populates="card_type")


class MonsterType(Base):
    __tablename__ = "monster_types"

    monster_type_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)

    # Back-reference to cards
    cards: Mapped[list["Card"]] = relationship(back_populates="monster_type")


class MonsterSubtype(Base):
    __tablename__ = "monster_subtypes"

    monster_subtype_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)

    # Back-reference to cards
    cards: Mapped[list["Card"]] = relationship(back_populates="monster_subtype")


class SpellType(Base):
    __tablename__ = "spell_types"

    spell_type_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)

    # Back-reference to cards
    cards: Mapped[list["Card"]] = relationship(back_populates="spell_type")


class TrapType(Base):
    __tablename__ = "trap_types"

    trap_type_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)

    # Back-reference to cards
    cards: Mapped[list["Card"]] = relationship(back_populates="trap_type")


class LinkMarkerDirection(Base):
    __tablename__ = "link_marker_directions"

    link_marker_direction_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    direction: Mapped[str] = mapped_column(String, unique=True)

    # Many-to-many relationship through card_link_marker_directions
    cards: Mapped[list["CardLinkMarkerDirection"]] = relationship(back_populates="link_marker_direction")


class Archetype(Base):
    __tablename__ = "archetypes"

    archetype_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)

    # Many-to-many relationship through card_archetypes
    cards: Mapped[list["CardArchetype"]] = relationship(back_populates="archetype")


class Set(Base):
    __tablename__ = "sets"

    set_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)
    code: Mapped[str] = mapped_column(String, unique=True)

    # Many-to-many relationship through card_sets
    card_sets: Mapped[list["CardSet"]] = relationship(back_populates="set")


class Rarity(Base):
    __tablename__ = "rarities"

    rarity_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, unique=True)

    # Many-to-many relationship through card_sets
    card_sets: Mapped[list["CardSet"]] = relationship(back_populates="rarity")


class BanStatus(Base):
    __tablename__ = "ban_statuses"

    ban_status_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(String, unique=True)

    # Back-reference to cards
    tcg_banned_cards: Mapped[list["Card"]] = relationship(foreign_keys="[Card.tcg_ban_status]", back_populates="tcg_ban")
    ocg_banned_cards: Mapped[list["Card"]] = relationship(foreign_keys="[Card.ocg_ban_status]", back_populates="ocg_ban")


class Card(Base):
    __tablename__ = "cards"

    card_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    passcode: Mapped[Optional[int]] = mapped_column(Integer, unique=True, nullable=True)
    konami_id: Mapped[int] = mapped_column(Integer, unique=True)
    card_type_id: Mapped[int] = mapped_column(ForeignKey("card_types.card_type_id"))
    name: Mapped[str] = mapped_column(String)
    effect: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    atk: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    def_: Mapped[Optional[int]] = mapped_column("def", Integer, nullable=True)
    level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    link_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pendulum_scale: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    genesys_points: Mapped[int] = mapped_column(Integer, default=0)
    master_duel_rarity: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    attribute_id: Mapped[Optional[int]] = mapped_column(ForeignKey("attributes.attribute_id"), nullable=True)
    monster_type_id: Mapped[Optional[int]] = mapped_column(ForeignKey("monster_types.monster_type_id"), nullable=True)
    monster_subtype_id: Mapped[Optional[int]] = mapped_column(ForeignKey("monster_subtypes.monster_subtype_id"), nullable=True)
    spell_type_id: Mapped[Optional[int]] = mapped_column(ForeignKey("spell_types.spell_type_id"), nullable=True)
    trap_type_id: Mapped[Optional[int]] = mapped_column(ForeignKey("trap_types.trap_type_id"), nullable=True)
    frame_id: Mapped[Optional[int]] = mapped_column(ForeignKey("frames.frame_id"), nullable=True)
    tcg_date: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    ocg_date: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    tcg_ban_status: Mapped[Optional[int]] = mapped_column(ForeignKey("ban_statuses.ban_status_id"), nullable=True)
    ocg_ban_status: Mapped[Optional[int]] = mapped_column(ForeignKey("ban_statuses.ban_status_id"), nullable=True)

    # Relationships
    attribute: Mapped[Optional["Attribute"]] = relationship(back_populates="cards")
    card_type: Mapped["CardType"] = relationship(back_populates="cards")
    frame: Mapped[Optional["Frame"]] = relationship(back_populates="cards")
    monster_type: Mapped[Optional["MonsterType"]] = relationship(back_populates="cards")
    monster_subtype: Mapped[Optional["MonsterSubtype"]] = relationship(back_populates="cards")
    spell_type: Mapped[Optional["SpellType"]] = relationship(back_populates="cards")
    trap_type: Mapped[Optional["TrapType"]] = relationship(back_populates="cards")
    tcg_ban: Mapped[Optional["BanStatus"]] = relationship(foreign_keys=[tcg_ban_status], back_populates="tcg_banned_cards")
    ocg_ban: Mapped[Optional["BanStatus"]] = relationship(foreign_keys=[ocg_ban_status], back_populates="ocg_banned_cards")

    # Many-to-many relationships
    archetypes: Mapped[list["CardArchetype"]] = relationship(back_populates="card")
    sets: Mapped[list["CardSet"]] = relationship(back_populates="card")
    link_markers: Mapped[list["CardLinkMarkerDirection"]] = relationship(back_populates="card")
    related_cards_source: Mapped[list["RelatedCard"]] = relationship(foreign_keys="[RelatedCard.card_id]", back_populates="card")
    related_cards_target: Mapped[list["RelatedCard"]] = relationship(foreign_keys="[RelatedCard.related_card_id]", back_populates="related_card")


# Junction tables for many-to-many relationships
class CardArchetype(Base):
    __tablename__ = "card_archetypes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    card_id: Mapped[int] = mapped_column(ForeignKey("cards.card_id"))
    archetype_id: Mapped[int] = mapped_column(ForeignKey("archetypes.archetype_id"))

    card: Mapped["Card"] = relationship(back_populates="archetypes")
    archetype: Mapped["Archetype"] = relationship(back_populates="cards")


class CardSet(Base):
    __tablename__ = "card_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    card_id: Mapped[int] = mapped_column(ForeignKey("cards.card_id"))
    set_id: Mapped[int] = mapped_column(ForeignKey("sets.set_id"))
    rarity_id: Mapped[int] = mapped_column(ForeignKey("rarities.rarity_id"))

    card: Mapped["Card"] = relationship(back_populates="sets")
    set: Mapped["Set"] = relationship(back_populates="card_sets")
    rarity: Mapped["Rarity"] = relationship(back_populates="card_sets")


class CardLinkMarkerDirection(Base):
    __tablename__ = "card_link_marker_directions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    card_id: Mapped[int] = mapped_column(ForeignKey("cards.card_id"))
    link_marker_direction_id: Mapped[int] = mapped_column(ForeignKey("link_marker_directions.link_marker_direction_id"))

    card: Mapped["Card"] = relationship(back_populates="link_markers")
    link_marker_direction: Mapped["LinkMarkerDirection"] = relationship(back_populates="cards")


class RelatedCard(Base):
    __tablename__ = "related_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    card_id: Mapped[int] = mapped_column(ForeignKey("cards.card_id"))
    related_card_id: Mapped[int] = mapped_column(ForeignKey("cards.card_id"))

    card: Mapped["Card"] = relationship(foreign_keys=[card_id], back_populates="related_cards_source")
    related_card: Mapped["Card"] = relationship(foreign_keys=[related_card_id], back_populates="related_cards_target")
