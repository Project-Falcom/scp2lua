"""Per-game profile, signature metadata, and i18n bundle loaders & validators."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
import re
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple


PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
GAMES_DIR = os.path.join(PACKAGE_DIR, "games")
DEFAULT_GAME = "sora1st"
BASE_LOCALE = "en"

LUA_KEYWORDS: FrozenSet[str] = frozenset({
    "and", "break", "do", "else", "elseif", "end", "false", "for", "function",
    "goto", "if", "in", "local", "nil", "not", "or", "repeat", "return",
    "then", "true", "until", "while",
})

FORBIDDEN_PARAM_NAMES: FrozenSet[str] = LUA_KEYWORDS | frozenset({"sora", "globals"})
PARAM_IDENT_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
GENERIC_ARG_RE = re.compile(r"^arg\d+$")
RESERVED_LOCAL_RE = re.compile(r"^(?:v\d+|_r[0-3]|arg\d+)$")
VALID_SCRIPT_DIRS: FrozenSet[str] = frozenset({"*", "ai", "ani", "battle", "minigame", "obj", "scena"})
VALID_TABLE_COMMENTS: FrozenSet[str] = frozenset({"item"})


@dataclass(frozen=True)
class CharaConstant:
    name: str
    value: int


@dataclass(frozen=True)
class EnumValue:
    name: str
    value: int


@dataclass(frozen=True)
class EnumSpec:
    name: str
    is_flags: bool = False
    values: Tuple[EnumValue, ...] = ()
    codes_with_arg: Tuple[int, ...] = ()
    item_arg_codes: Tuple[int, ...] = ()

    @property
    def value_to_name(self) -> Dict[int, str]:
        return {v.value: v.name for v in self.values}

    @property
    def bit_to_name(self) -> Dict[int, str]:
        return {v.value: v.name for v in self.values if v.value > 0 and (v.value & (v.value - 1)) == 0}

    @staticmethod
    def from_dict(name: str, d: Dict[str, Any]) -> "EnumSpec":
        vals = tuple(
            EnumValue(name=str(item["name"]), value=int(item["value"]))
            for item in d.get("values", [])
        )
        cwa = tuple(int(x) for x in d.get("codes_with_arg", []))
        iac = tuple(int(x) for x in d.get("item_arg_codes", []))
        return EnumSpec(
            name=name,
            is_flags=bool(d.get("is_flags", False)),
            values=vals,
            codes_with_arg=cwa,
            item_arg_codes=iac,
        )

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "is_flags": self.is_flags,
            "values": [{"name": v.name, "value": v.value} for v in self.values],
        }
        if self.codes_with_arg:
            out["codes_with_arg"] = list(self.codes_with_arg)
        if self.item_arg_codes:
            out["item_arg_codes"] = list(self.item_arg_codes)
        return out


@dataclass
class GameProfile:
    game_id: str
    display_name: str
    default_script_prefix: str
    groups: Dict[int, str]
    capacities: Dict[int, int]
    chara_constants: List[CharaConstant]
    group_strip_prefixes: Dict[str, Tuple[str, ...]] = field(default_factory=dict)
    foreign_prefix_owner: Dict[str, int] = field(default_factory=dict)
    inline_canonical_names: Dict[Tuple[int, int], str] = field(default_factory=dict)
    command_semantics: Dict[Tuple[int, int], Tuple[str, bool]] = field(default_factory=dict)
    no_chara_symbol_calls: FrozenSet[str] = field(default_factory=frozenset)
    profile_dir: Optional[str] = None

    @property
    def chara_id_to_name(self) -> Dict[int, str]:
        return {c.value: c.name for c in self.chara_constants}

    @property
    def group_name_to_id(self) -> Dict[str, int]:
        return {name: gid for gid, name in self.groups.items()}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": 1,
            "game_id": self.game_id,
            "display_name": self.display_name,
            "default_script_prefix": self.default_script_prefix,
            "groups": {str(k): v for k, v in sorted(self.groups.items())},
            "capacities": {str(k): v for k, v in sorted(self.capacities.items())},
            "chara_constants": [{"name": c.name, "value": c.value} for c in self.chara_constants],
            "group_strip_prefixes": {k: list(v) for k, v in self.group_strip_prefixes.items()},
            "foreign_prefix_owner": dict(self.foreign_prefix_owner),
            "inline_canonical_names": {
                f"{g}:{c}": name for (g, c), name in sorted(self.inline_canonical_names.items())
            },
            "command_semantics": {
                f"{g}:{c}": [ret, ro] for (g, c), (ret, ro) in sorted(self.command_semantics.items())
            },
            "no_chara_symbol_calls": sorted(self.no_chara_symbol_calls),
        }

    @staticmethod
    def from_dict(d: Dict[str, Any], profile_dir: Optional[str] = None) -> "GameProfile":
        groups = {int(k): str(v) for k, v in d["groups"].items()}
        capacities = {int(k): int(v) for k, v in d["capacities"].items()}
        chara_constants = [
            CharaConstant(name=str(item["name"]), value=int(item["value"]))
            for item in d.get("chara_constants", [])
        ]
        strip_prefixes = {
            str(k): tuple(str(x) for x in v)
            for k, v in d.get("group_strip_prefixes", {}).items()
        }
        foreign_owner = {str(k): int(v) for k, v in d.get("foreign_prefix_owner", {}).items()}
        inline_names: Dict[Tuple[int, int], str] = {}
        for key, val in d.get("inline_canonical_names", {}).items():
            gs, cs = str(key).split(":", 1)
            inline_names[(int(gs), int(cs))] = str(val)
        semantics: Dict[Tuple[int, int], Tuple[str, bool]] = {}
        for key, val in d.get("command_semantics", {}).items():
            gs, cs = str(key).split(":", 1)
            semantics[(int(gs), int(cs))] = (str(val[0]), bool(val[1]))
        no_sym = frozenset(str(x) for x in d.get("no_chara_symbol_calls", []))
        return GameProfile(
            game_id=str(d["game_id"]),
            display_name=str(d.get("display_name", d["game_id"])),
            default_script_prefix=str(d.get("default_script_prefix", "script_sc/")),
            groups=groups,
            capacities=capacities,
            chara_constants=chara_constants,
            group_strip_prefixes=strip_prefixes,
            foreign_prefix_owner=foreign_owner,
            inline_canonical_names=inline_names,
            command_semantics=semantics,
            no_chara_symbol_calls=no_sym,
            profile_dir=profile_dir,
        )

    @staticmethod
    def load(game_json_path: str) -> "GameProfile":
        with open(game_json_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return GameProfile.from_dict(data, profile_dir=os.path.dirname(os.path.abspath(game_json_path)))


@dataclass(frozen=True)
class ParamSpec:
    name: str
    type: str
    enum: Optional[str] = None
    table_comment: Optional[str] = None
    table_alias: Optional[str] = None


@dataclass(frozen=True)
class CommandSignature:
    params: Tuple[ParamSpec, ...] = ()
    variadic_type: Optional[str] = None
    variadic_enum: Optional[str] = None
    variadic_table_alias: Optional[str] = None
    return_type: Optional[str] = None

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "CommandSignature":
        params = tuple(
            ParamSpec(
                name=str(p["name"]),
                type=str(p["type"]),
                enum=str(p["enum"]) if p.get("enum") is not None else None,
                table_comment=str(p["table_comment"]) if p.get("table_comment") is not None else None,
                table_alias=str(p["table_alias"]) if p.get("table_alias") is not None else None,
            )
            for p in d.get("params", [])
        )
        vtype = d.get("variadic_type")
        venum = d.get("variadic_enum")
        vtalias = d.get("variadic_table_alias")
        rtype = d.get("return_type")
        return CommandSignature(
            params=params,
            variadic_type=str(vtype) if vtype is not None else None,
            variadic_enum=str(venum) if venum is not None else None,
            variadic_table_alias=str(vtalias) if vtalias is not None else None,
            return_type=str(rtype) if rtype is not None else None,
        )

    def to_dict(self) -> Dict[str, Any]:
        plist = []
        for p in self.params:
            pd: Dict[str, Any] = {"name": p.name, "type": p.type}
            if p.enum is not None:
                pd["enum"] = p.enum
            if p.table_comment is not None:
                pd["table_comment"] = p.table_comment
            if p.table_alias is not None:
                pd["table_alias"] = p.table_alias
            plist.append(pd)
        out: Dict[str, Any] = {"params": plist}
        if self.variadic_type is not None:
            out["variadic_type"] = self.variadic_type
        if self.variadic_enum is not None:
            out["variadic_enum"] = self.variadic_enum
        if self.variadic_table_alias is not None:
            out["variadic_table_alias"] = self.variadic_table_alias
        if self.return_type is not None:
            out["return_type"] = self.return_type
        return out


@dataclass(frozen=True)
class ScriptParamSpec:
    name: Optional[str] = None
    enum: Optional[str] = None
    table_comment: Optional[str] = None

    @staticmethod
    def from_value(v: Any) -> "ScriptParamSpec":
        if v is None:
            return ScriptParamSpec()
        if isinstance(v, str):
            return ScriptParamSpec(name=v)
        if isinstance(v, dict):
            name = v.get("name")
            enm = v.get("enum")
            tcmt = v.get("table_comment")
            return ScriptParamSpec(
                name=str(name) if name is not None else None,
                enum=str(enm) if enm is not None else None,
                table_comment=str(tcmt) if tcmt is not None else None,
            )
        raise TypeError(f"Unsupported script param entry: {type(v).__name__}")

    def to_value(self) -> Any:
        if self.enum is None and self.table_comment is None:
            return self.name
        out: Dict[str, Any] = {}
        if self.name is not None:
            out["name"] = self.name
        if self.enum is not None:
            out["enum"] = self.enum
        if self.table_comment is not None:
            out["table_comment"] = self.table_comment
        return out


@dataclass(frozen=True)
class ScriptFunctionSignature:
    script_dir: str
    func: str
    params: Tuple[ScriptParamSpec, ...] = ()

    @property
    def key(self) -> Tuple[str, str, int]:
        return (self.script_dir, self.func, len(self.params))

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "ScriptFunctionSignature":
        return ScriptFunctionSignature(
            script_dir=str(d["script_dir"]),
            func=str(d["func"]),
            params=tuple(ScriptParamSpec.from_value(p) for p in d.get("params", [])),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "script_dir": self.script_dir,
            "func": self.func,
            "params": [p.to_value() for p in self.params],
        }


def extract_script_dir(rel_path: Optional[str]) -> Optional[str]:
    """Extract canonical script subdirectory from a path such as 'script_sc/ani/chr0000.dat'.

    Returns None for bare filenames or paths without a recognized script directory segment.
    """
    if not rel_path:
        return None
    norm = rel_path.replace("\\", "/")
    parts = [p for p in norm.split("/") if p]
    if len(parts) < 2:
        return None
    for seg in reversed(parts[:-1]):
        low = seg.lower()
        if low in VALID_SCRIPT_DIRS and low != "*":
            return low
    return None


@dataclass
class LocaleBundle:
    lang: str
    ui: Dict[str, str] = field(default_factory=dict)
    chara: Dict[str, str] = field(default_factory=dict)
    enums: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    groups: Dict[str, str] = field(default_factory=dict)
    builtins: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    commands: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    @staticmethod
    def from_dict(d: Dict[str, Any], lang: Optional[str] = None) -> "LocaleBundle":
        return LocaleBundle(
            lang=str(lang or d.get("lang", BASE_LOCALE)),
            ui={str(k): str(v) for k, v in d.get("ui", {}).items()},
            chara={str(k): str(v) for k, v in d.get("chara", {}).items()},
            enums=dict(d.get("enums", {})),
            groups={str(k): str(v) for k, v in d.get("groups", {}).items()},
            builtins=dict(d.get("builtins", {})),
            commands=dict(d.get("commands", {})),
        )

    @staticmethod
    def load(path: str) -> "LocaleBundle":
        stem = os.path.splitext(os.path.basename(path))[0]
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return LocaleBundle.from_dict(data, lang=str(data.get("lang", stem)))


def resolve_game_dir(game_id: str, games_root: str = GAMES_DIR) -> str:
    return os.path.join(games_root, game_id)


def list_available_games(games_root: str = GAMES_DIR) -> List[str]:
    if not os.path.isdir(games_root):
        return []
    out: List[str] = []
    for name in sorted(os.listdir(games_root)):
        if os.path.isfile(os.path.join(games_root, name, "game.json")):
            out.append(name)
    return out


def load_game_profile(game_id: str = DEFAULT_GAME, games_root: str = GAMES_DIR) -> GameProfile:
    gdir = resolve_game_dir(game_id, games_root)
    gpath = os.path.join(gdir, "game.json")
    if not os.path.isfile(gpath):
        raise FileNotFoundError(f"Game profile not found: {gpath}")
    return GameProfile.load(gpath)


def load_signatures(path: str) -> Dict[str, CommandSignature]:
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    raw = data.get("commands", data) if isinstance(data, dict) else {}
    return {str(k): CommandSignature.from_dict(v) for k, v in raw.items()}


def load_enums(path: str) -> Dict[str, EnumSpec]:
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    raw = data.get("enums", data) if isinstance(data, dict) else {}
    return {str(k): EnumSpec.from_dict(str(k), v) for k, v in raw.items()}


def load_script_functions_list(path: str) -> List[ScriptFunctionSignature]:
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    raw = data.get("functions", []) if isinstance(data, dict) else data
    if not isinstance(raw, list):
        return []
    return [ScriptFunctionSignature.from_dict(item) for item in raw]


def load_script_functions(path: str) -> Dict[Tuple[str, str, int], ScriptFunctionSignature]:
    return {sig.key: sig for sig in load_script_functions_list(path)}


def load_locales(i18n_dir: str) -> Dict[str, LocaleBundle]:
    out: Dict[str, LocaleBundle] = {}
    if not os.path.isdir(i18n_dir):
        return out
    for fn in sorted(os.listdir(i18n_dir)):
        if not fn.endswith(".json"):
            continue
        bundle = LocaleBundle.load(os.path.join(i18n_dir, fn))
        out[bundle.lang] = bundle
    return out


def validate_game_data(
    profile: GameProfile,
    entries: Sequence[Any],
    signatures: Dict[str, CommandSignature],
    locales: Dict[str, LocaleBundle],
    *,
    enums: Optional[Dict[str, EnumSpec]] = None,
    script_functions: Optional[Any] = None,
    require_complete: bool = True,
    forbid_generic_args: bool = True,
    require_return_docs: bool = False,
) -> List[str]:
    """Validate signatures, enums, and i18n bundles against profile and commands.

    Returns a list of error strings (empty list means valid).
    """
    errors: List[str] = []
    by_full = {e.full_name: e for e in entries}
    chara_names = {c.name for c in profile.chara_constants}
    group_names = set(profile.groups.values())
    enum_map = enums or {}
    valid_enum_refs = set(enum_map.keys()) | {"chara"}

    for fn in sorted(signatures):
        if fn not in by_full:
            errors.append(f"signatures.json: unknown command '{fn}'")

    for e in entries:
        sig = signatures.get(e.full_name)
        if sig is None:
            if require_complete:
                errors.append(f"signatures.json: missing command '{e.full_name}'")
            continue

        if e.is_variadic:
            if sig.variadic_type is None:
                errors.append(f"signatures.json: variadic command '{e.full_name}' missing variadic_type")
        else:
            if len(sig.params) != e.param_count:
                errors.append(
                    f"signatures.json: '{e.full_name}' param count mismatch "
                    f"(sig={len(sig.params)} != cmd={e.param_count})"
                )

        seen_names: set[str] = set()
        varout_set = set(e.varout_params)
        for idx, p in enumerate(sig.params):
            if not PARAM_IDENT_RE.match(p.name):
                errors.append(f"signatures.json: '{e.full_name}' invalid param name '{p.name}'")
            if p.name in FORBIDDEN_PARAM_NAMES:
                errors.append(f"signatures.json: '{e.full_name}' forbidden param name '{p.name}'")
            if forbid_generic_args and GENERIC_ARG_RE.match(p.name):
                errors.append(f"signatures.json: '{e.full_name}' generic placeholder param name '{p.name}'")
            if p.name in seen_names:
                errors.append(f"signatures.json: '{e.full_name}' duplicate param name '{p.name}'")
            seen_names.add(p.name)
            if idx in varout_set and p.type != "SoraRef":
                errors.append(
                    f"signatures.json: '{e.full_name}' varout param #{idx} ('{p.name}') "
                    f"must have type 'SoraRef', got '{p.type}'"
                )
            if p.enum is not None and p.enum not in valid_enum_refs:
                errors.append(
                    f"signatures.json: '{e.full_name}' param '{p.name}' references unknown enum '{p.enum}'"
                )
        if sig.variadic_enum is not None and sig.variadic_enum not in valid_enum_refs:
            errors.append(
                f"signatures.json: '{e.full_name}' variadic_enum references unknown enum '{sig.variadic_enum}'"
            )

    for lang, bundle in sorted(locales.items()):
        for cname in sorted(bundle.chara):
            if cname not in chara_names:
                errors.append(f"i18n/{lang}.json: unknown chara constant '{cname}'")
        for gname in sorted(bundle.groups):
            if gname not in group_names:
                errors.append(f"i18n/{lang}.json: unknown group '{gname}'")
        for ename, edoc in sorted(bundle.enums.items()):
            if ename not in enum_map:
                errors.append(f"i18n/{lang}.json: unknown enum '{ename}'")
                continue
            valid_members = {v.name for v in enum_map[ename].values}
            for mname in sorted(edoc.get("values", {})):
                if mname not in valid_members:
                    errors.append(f"i18n/{lang}.json: enum '{ename}' unknown member '{mname}'")
        for fn, cdoc in sorted(bundle.commands.items()):
            if fn not in by_full:
                errors.append(f"i18n/{lang}.json: unknown command '{fn}'")
                continue
            sig = signatures.get(fn)
            if sig is not None:
                sig_pnames = {p.name for p in sig.params}
                for pname in sorted(cdoc.get("params", {})):
                    if pname not in sig_pnames:
                        errors.append(f"i18n/{lang}.json: '{fn}' unknown param '{pname}'")
        if require_complete:
            for c in profile.chara_constants:
                if not bundle.chara.get(c.name, "").strip():
                    errors.append(f"i18n/{lang}.json: missing chara doc '{c.name}'")
            for ename, espec in sorted(enum_map.items()):
                edoc = bundle.enums.get(ename)
                if not edoc or not str(edoc.get("doc", "")).strip():
                    errors.append(f"i18n/{lang}.json: missing enum doc '{ename}'")
                    continue
                vdocs = edoc.get("values", {})
                for v in espec.values:
                    if not str(vdocs.get(v.name, "")).strip():
                        errors.append(f"i18n/{lang}.json: enum '{ename}' missing member doc '{v.name}'")
            for e in entries:
                cdoc = bundle.commands.get(e.full_name)
                if not cdoc or not str(cdoc.get("doc", "")).strip():
                    errors.append(f"i18n/{lang}.json: missing command doc '{e.full_name}'")
                    continue
                sig = signatures.get(e.full_name)
                if sig is not None:
                    pdocs = cdoc.get("params", {})
                    for p in sig.params:
                        if not str(pdocs.get(p.name, "")).strip():
                            errors.append(f"i18n/{lang}.json: '{e.full_name}' missing param doc '{p.name}'")
                    if e.is_variadic and not str(cdoc.get("variadic_doc", "")).strip():
                        errors.append(f"i18n/{lang}.json: '{e.full_name}' missing variadic_doc")
                    if require_return_docs:
                        has_ret = (
                            (sig.return_type is not None and sig.return_type != "void")
                            or (sig.return_type is None and e.return_type in ("bool", "int"))
                        )
                        if has_ret and not str(cdoc.get("return_doc", "")).strip():
                            errors.append(f"i18n/{lang}.json: '{e.full_name}' missing return_doc")

    if script_functions is not None:
        sf_items: Sequence[ScriptFunctionSignature] = (
            list(script_functions.values()) if isinstance(script_functions, dict) else script_functions
        )
        seen_sf_keys: set[Tuple[str, str, int]] = set()
        for sf in sf_items:
            label = f"{sf.script_dir}/{sf.func}({len(sf.params)})"
            if sf.script_dir not in VALID_SCRIPT_DIRS:
                errors.append(f"script_functions.json: '{label}' invalid script_dir '{sf.script_dir}'")
            if not sf.func or not sf.func.strip():
                errors.append(f"script_functions.json: '{label}' empty func name")
            if len(sf.params) == 0:
                errors.append(f"script_functions.json: '{label}' must have at least 1 param")
            if sf.key in seen_sf_keys:
                errors.append(f"script_functions.json: duplicate entry '{label}'")
            seen_sf_keys.add(sf.key)
            has_any_metadata = False
            seen_pnames: set[str] = set()
            for idx, sp in enumerate(sf.params):
                if sp.name is not None:
                    has_any_metadata = True
                    if not PARAM_IDENT_RE.match(sp.name):
                        errors.append(f"script_functions.json: '{label}' param #{idx} invalid name '{sp.name}'")
                    if sp.name in FORBIDDEN_PARAM_NAMES:
                        errors.append(f"script_functions.json: '{label}' param #{idx} forbidden name '{sp.name}'")
                    if RESERVED_LOCAL_RE.match(sp.name):
                        errors.append(f"script_functions.json: '{label}' param #{idx} reserved name '{sp.name}'")
                    if sp.name in seen_pnames:
                        errors.append(f"script_functions.json: '{label}' duplicate param name '{sp.name}'")
                    seen_pnames.add(sp.name)
                if sp.enum is not None:
                    has_any_metadata = True
                    if sp.enum not in valid_enum_refs:
                        errors.append(
                            f"script_functions.json: '{label}' param #{idx} references unknown enum '{sp.enum}'"
                        )
                if sp.table_comment is not None:
                    has_any_metadata = True
                    if sp.table_comment not in VALID_TABLE_COMMENTS:
                        errors.append(
                            f"script_functions.json: '{label}' param #{idx} unknown table_comment '{sp.table_comment}'"
                        )
            if sf.params and not has_any_metadata:
                errors.append(f"script_functions.json: '{label}' has no parameter names or metadata")

    return errors
