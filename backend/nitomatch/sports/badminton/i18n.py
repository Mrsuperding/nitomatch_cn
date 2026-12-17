"""Strings burnt into the HUD video (the web UI has its own translations)."""

from __future__ import annotations

import functools

import yaml

from nitomatch.core.config import KNOWLEDGE_DIR

HUD_STRINGS = {
    "fr": {
        "time": "TEMPS",
        "mode": "MODE",
        "singles": "SIMPLE",
        "doubles": "DOUBLE",
        "peak": "PIC DE VITESSE",
        "court_map": "CARTE DU TERRAIN",
        "positions": "POSITIONS",
        "energy": "ÉNERGIE",
        "move": "MOUV.",
        "speed_unit": "km/h",
        "dist_unit": "m",
        "front_back": "AVANT / ARRIÈRE",
        "side_by_side": "CÔTE À CÔTE",
        "transition": "TRANSITION",
        "attack": "ATTAQUE",
        "defense": "DÉFENSE",
        "team_a": "ÉQUIPE A",
        "team_b": "ÉQUIPE B",
        "player": "J",
        "sprint": "SPRINT",
        "lost": "RECHERCHE…",
        "rally_time": "TEMPS D'ÉCHANGE",
        "rally": "ÉCHANGE",
        "shots": "COUPS",
        "shot": "COUP",
        "shuttle": "VOLANT",
        "smash_radar": "RADAR SMASH",
        "record": "RECORD",
        "score": "SCORE",
        "lock_on": "VERROUILLÉ",
        "searching": "RECHERCHE",
        "point": "POINT",
        "winner": "COUP GAGNANT",
        "out": "FAUTE · OUT",
        "net": "FAUTE · FILET",
        "undetermined": "POINT (ESTIMÉ)",
        "serve": "POINT · SERVICE SUIVANT",
        "missed": "POINT",
        "in": "IN",
        "out_short": "OUT",
        "net_short": "FILET",
    },
    "en": {
        "time": "TIME",
        "mode": "MODE",
        "singles": "SINGLES",
        "doubles": "DOUBLES",
        "peak": "PEAK SPEED",
        "court_map": "COURT MAP",
        "positions": "POSITIONS",
        "energy": "STAMINA",
        "move": "MOVE",
        "speed_unit": "km/h",
        "dist_unit": "m",
        "front_back": "FRONT / BACK",
        "side_by_side": "SIDE BY SIDE",
        "transition": "TRANSITION",
        "attack": "ATTACK",
        "defense": "DEFENCE",
        "team_a": "TEAM A",
        "team_b": "TEAM B",
        "player": "P",
        "sprint": "SPRINT",
        "lost": "SEARCHING…",
        "rally_time": "RALLY TIME",
        "rally": "RALLY",
        "shots": "SHOTS",
        "shot": "SHOT",
        "shuttle": "SHUTTLE",
        "smash_radar": "SMASH RADAR",
        "record": "RECORD",
        "score": "SCORE",
        "lock_on": "LOCK ON",
        "searching": "SEARCHING",
        "point": "POINT",
        "winner": "WINNER",
        "out": "FAULT · OUT",
        "net": "FAULT · NET",
        "undetermined": "POINT (ESTIMATED)",
        "serve": "POINT · NEXT SERVE",
        "missed": "POINT",
        "in": "IN",
        "out_short": "OUT",
        "net_short": "NET",
    },
    "zh": {
        "time": "时间",
        "mode": "模式",
        "singles": "单打",
        "doubles": "双打",
        "peak": "最高球速",
        "court_map": "场地俯视图",
        "positions": "站位",
        "energy": "体力",
        "move": "移动",
        "speed_unit": "km/h",
        "dist_unit": "m",
        "front_back": "前后站位",
        "side_by_side": "左右站位",
        "transition": "轮转",
        "attack": "进攻",
        "defense": "防守",
        "team_a": "A队",
        "team_b": "B队",
        "player": "球员",
        "sprint": "冲刺",
        "lost": "搜索中…",
        "rally_time": "回合时间",
        "rally": "回合",
        "shots": "拍数",
        "shot": "击球",
        "shuttle": "羽毛球",
        "smash_radar": "杀球雷达",
        "record": "纪录",
        "score": "比分",
        "lock_on": "已锁定",
        "searching": "搜索中",
        "point": "得分",
        "winner": "制胜球",
        "out": "出界",
        "net": "下网",
        "undetermined": "得分（推算）",
        "serve": "得分 · 下一球发球",
        "missed": "得分",
        "in": "界内",
        "out_short": "出界",
        "net_short": "下网",
    },
}


def strings(lang: str) -> dict[str, str]:
    return HUD_STRINGS.get(lang, HUD_STRINGS["en"])


@functools.lru_cache(maxsize=1)
def _knowledge() -> dict:
    with open(KNOWLEDGE_DIR / "shots.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _shots() -> dict:
    return _knowledge()["shots"]


def shot_label(shot: str, lang: str) -> str:
    """Short HUD label of a stroke, from the knowledge base (knowledge/shots.yaml)."""
    info = _shots().get(shot)
    if not info:
        return "?"
    hud = info.get("hud", {})
    return hud.get(lang) or hud.get("en") or info.get(lang) or info.get("en") or shot.upper()


def shot_details(hit, lang: str) -> str:
    """How a shot was played, on one HUD line: side of the stroke, where it went, then the
    contact height (strokes played from below the head) or the jump (smashes). Empty when
    the picture told nothing."""
    q = _knowledge().get("qualifiers", {})

    def say(node: dict) -> str:
        return node.get(lang) or node.get("en") or ""

    parts = [say(q.get(key, {}).get(getattr(hit, key), {})) for key in ("stroke", "course")]
    if hit.jump_m > 0 and hit.kind == "smash":
        parts.append((say(q.get("jump", {})) or "{cm} cm").format(cm=round(hit.jump_m * 100)))
    elif hit.contact != "overhead":
        parts.append(say(q.get("height", {}).get(hit.height, {})))
    return " · ".join((p if lang == "zh" else p.upper()) for p in parts if p)
