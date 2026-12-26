"""Relational representation of canonical football records."""
from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import (BigInteger, CheckConstraint, Date, DateTime, Float, ForeignKey,
                        ForeignKeyConstraint, Index, Integer, JSON, String, Text,
                        UniqueConstraint, Uuid)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


JSON_DATA = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
SOURCE_UUID = Uuid(as_uuid=False)


class Competition(Base):
    __tablename__ = "competitions"
    competition_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str | None] = mapped_column(String(200))
    country: Mapped[str | None] = mapped_column(String(200))


class Season(Base):
    __tablename__ = "seasons"
    season_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str | None] = mapped_column(String(100))


class CompetitionSeason(Base):
    __tablename__ = "competition_seasons"
    competition_id: Mapped[int] = mapped_column(ForeignKey("competitions.competition_id"), primary_key=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.season_id"), primary_key=True)
    competition = relationship(Competition)
    season = relationship(Season)


class Team(Base):
    __tablename__ = "teams"
    team_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str | None] = mapped_column(String(200))


class Player(Base):
    __tablename__ = "players"
    player_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str | None] = mapped_column(String(250))
    nickname: Mapped[str | None] = mapped_column(String(200))


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        ForeignKeyConstraint(["competition_id", "season_id"],
                             ["competition_seasons.competition_id", "competition_seasons.season_id"]),
        CheckConstraint("home_team_id <> away_team_id", name="ck_match_distinct_teams"),
        Index("ix_matches_competition_season", "competition_id", "season_id"),
    )
    match_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    competition_id: Mapped[int] = mapped_column(Integer)
    season_id: Mapped[int] = mapped_column(Integer)
    home_team_id: Mapped[int] = mapped_column(ForeignKey("teams.team_id"))
    away_team_id: Mapped[int] = mapped_column(ForeignKey("teams.team_id"))
    date: Mapped[date | None] = mapped_column(Date)
    home_score: Mapped[int | None] = mapped_column(Integer)
    away_score: Mapped[int | None] = mapped_column(Integer)
    competition_season = relationship(CompetitionSeason)
    home_team = relationship(Team, foreign_keys=[home_team_id])
    away_team = relationship(Team, foreign_keys=[away_team_id])


class Lineup(Base):
    __tablename__ = "lineups"
    __table_args__ = (
        UniqueConstraint("match_id", "player_id", name="uq_lineup_match_player"),
        Index("ix_lineups_player", "player_id"),
    )
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.match_id"), primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.team_id"), primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.player_id"), primary_key=True)
    attributes: Mapped[dict] = mapped_column(JSON_DATA, default=dict)
    match = relationship(Match)
    team = relationship(Team)
    player = relationship(Player)


class PositionInterval(Base):
    __tablename__ = "position_intervals"
    __table_args__ = (
        ForeignKeyConstraint(["match_id", "player_id"], ["lineups.match_id", "lineups.player_id"]),
        CheckConstraint("ordinal >= 0", name="ck_position_ordinal"),
    )
    match_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    player_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    ordinal: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    position_id: Mapped[int | None] = mapped_column(Integer)
    position: Mapped[str | None] = mapped_column(String(100))
    from_time: Mapped[str | None] = mapped_column(String(32))
    to_time: Mapped[str | None] = mapped_column(String(32))
    from_period: Mapped[int | None] = mapped_column(Integer)
    to_period: Mapped[int | None] = mapped_column(Integer)
    attributes: Mapped[dict] = mapped_column(JSON_DATA, default=dict)
    lineup = relationship(Lineup, viewonly=True)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        ForeignKeyConstraint(["match_id", "team_id", "player_id"],
                             ["lineups.match_id", "lineups.team_id", "lineups.player_id"]),
        UniqueConstraint("match_id", "event_index", name="uq_event_match_index"),
        Index("ix_events_match_type", "match_id", "event_type_id"),
        Index("ix_events_player", "player_id"),
        Index("ix_events_match_period", "match_id", "period", "elapsed_ms"),
        CheckConstraint("elapsed_ms >= 0", name="ck_event_elapsed"),
    )
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.match_id"), primary_key=True)
    event_id: Mapped[str] = mapped_column(SOURCE_UUID, primary_key=True)
    event_index: Mapped[int] = mapped_column(Integer)
    period: Mapped[int] = mapped_column(Integer)
    timestamp: Mapped[str] = mapped_column(String(32))
    elapsed_ms: Mapped[int] = mapped_column(BigInteger)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.team_id"))
    player_id: Mapped[int | None] = mapped_column(Integer)
    event_type_id: Mapped[int] = mapped_column(Integer)
    event_type_name: Mapped[str | None] = mapped_column(String(100))
    possession_id: Mapped[int | None] = mapped_column(Integer)
    possession_team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.team_id"))
    location: Mapped[list | None] = mapped_column(JSON_DATA)
    attributes: Mapped[dict] = mapped_column(JSON_DATA, default=dict)
    match = relationship(Match)
    lineup = relationship(Lineup, viewonly=True)
    pass_record = relationship("Pass", uselist=False, back_populates="event")
    shot = relationship("Shot", uselist=False, back_populates="event")


class Pass(Base):
    __tablename__ = "passes"
    __table_args__ = (
        ForeignKeyConstraint(["match_id", "event_id"], ["events.match_id", "events.event_id"]),
        ForeignKeyConstraint(["match_id", "recipient_id"], ["lineups.match_id", "lineups.player_id"]),
        Index("ix_passes_recipient", "recipient_id"),
    )
    match_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    event_id: Mapped[str] = mapped_column(SOURCE_UUID, primary_key=True)
    recipient_id: Mapped[int | None] = mapped_column(Integer)
    outcome: Mapped[dict | None] = mapped_column(JSON_DATA)
    end_location: Mapped[list | None] = mapped_column(JSON_DATA)
    length: Mapped[float | None] = mapped_column(Float)
    angle: Mapped[float | None] = mapped_column(Float)
    attributes: Mapped[dict] = mapped_column(JSON_DATA, default=dict)
    event = relationship(Event, back_populates="pass_record")


class Shot(Base):
    __tablename__ = "shots"
    __table_args__ = (
        ForeignKeyConstraint(["match_id", "event_id"], ["events.match_id", "events.event_id"]),
        CheckConstraint("xg IS NULL OR (xg >= 0 AND xg <= 1)", name="ck_shot_xg"),
    )
    match_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    event_id: Mapped[str] = mapped_column(SOURCE_UUID, primary_key=True)
    xg: Mapped[float | None] = mapped_column(Float)
    outcome: Mapped[dict | None] = mapped_column(JSON_DATA)
    end_location: Mapped[list | None] = mapped_column(JSON_DATA)
    attributes: Mapped[dict] = mapped_column(JSON_DATA, default=dict)
    event = relationship(Event, back_populates="shot")


class Substitution(Base):
    __tablename__ = "substitutions"
    __table_args__ = (
        ForeignKeyConstraint(["match_id", "event_id"], ["events.match_id", "events.event_id"]),
        ForeignKeyConstraint(["match_id", "outgoing_player_id"], ["lineups.match_id", "lineups.player_id"]),
        ForeignKeyConstraint(["match_id", "replacement_player_id"], ["lineups.match_id", "lineups.player_id"]),
    )
    match_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    event_id: Mapped[str] = mapped_column(SOURCE_UUID, primary_key=True)
    outgoing_player_id: Mapped[int | None] = mapped_column(Integer)
    replacement_player_id: Mapped[int | None] = mapped_column(Integer)
    outcome: Mapped[dict | None] = mapped_column(JSON_DATA)
    attributes: Mapped[dict] = mapped_column(JSON_DATA, default=dict)


class EventLink(Base):
    __tablename__ = "event_links"
    __table_args__ = (
        ForeignKeyConstraint(["match_id", "event_id"], ["events.match_id", "events.event_id"]),
        ForeignKeyConstraint(["match_id", "target_event_id"], ["events.match_id", "events.event_id"],
                             deferrable=True, initially="DEFERRED"),
        Index("ix_event_links_target", "match_id", "target_event_id"),
    )
    match_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    event_id: Mapped[str] = mapped_column(SOURCE_UUID, primary_key=True)
    target_event_id: Mapped[str] = mapped_column(SOURCE_UUID, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), primary_key=True)


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"
    __table_args__ = (Index("ix_ingestion_runs_match", "match_id"),)
    run_id: Mapped[str] = mapped_column(SOURCE_UUID, primary_key=True, default=lambda: str(uuid4()))
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.match_id"))
    source_revision: Mapped[str] = mapped_column(String(40))
    input_fingerprint: Mapped[str] = mapped_column(String(64))
    normalization_version: Mapped[str] = mapped_column(String(32))
    canonical_version: Mapped[str] = mapped_column(String(32))
    provenance: Mapped[dict] = mapped_column(JSON_DATA)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    match = relationship(Match)
