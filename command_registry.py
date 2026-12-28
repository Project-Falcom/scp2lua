"""Game-profile-driven command registry built from verified #scp .dat wrappers."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from .game_profile import DEFAULT_GAME, GameProfile, LUA_KEYWORDS, load_game_profile
from .pac_reader import iter_pac_entries
from .scp_parser import (
    Opcode,
    ScpFunction,
    TaggedValue,
    ValueType,
    parse_scp,
)


@dataclass(frozen=True)
class ArgSlotSpec:
    kind: str  # "param", "int", "float", "string"
    value: Any  # param index (int) or literal value

    def to_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "value": self.value}

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "ArgSlotSpec":
        return ArgSlotSpec(kind=d["kind"], value=d["value"])


@dataclass
class CommandEntry:
    group: int
    group_name: str
    command: int
    method: str
    full_name: str  # "sora.<group>.<method>"
    wrapper_name: str
    is_variadic: bool = False
    is_alias: bool = False
    param_count: int = 0
    defaults: List[Dict[str, Any]] = field(default_factory=list)
    varout_params: List[int] = field(default_factory=list)
    # Maps each CMD argument index (0..cmd_argc-1) to caller param or fixed constant
    arg_map: List[ArgSlotSpec] = field(default_factory=list)
    doc: str = ""
    return_type: str = "any"  # "bool" | "int" | "any"
    is_readonly: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "group": self.group,
            "group_name": self.group_name,
            "command": self.command,
            "method": self.method,
            "full_name": self.full_name,
            "wrapper_name": self.wrapper_name,
            "is_variadic": self.is_variadic,
            "is_alias": self.is_alias,
            "param_count": self.param_count,
            "defaults": self.defaults,
            "varout_params": self.varout_params,
            "arg_map": [a.to_dict() for a in self.arg_map],
            "doc": self.doc,
            "return_type": self.return_type,
            "is_readonly": self.is_readonly,
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "CommandEntry":
        return CommandEntry(
            group=d["group"],
            group_name=d["group_name"],
            command=d["command"],
            method=d["method"],
            full_name=d["full_name"],
            wrapper_name=d["wrapper_name"],
            is_variadic=d.get("is_variadic", False),
            is_alias=d.get("is_alias", False),
            param_count=d.get("param_count", 0),
            defaults=d.get("defaults", []),
            varout_params=d.get("varout_params", []),
            arg_map=[ArgSlotSpec.from_dict(x) for x in d.get("arg_map", [])],
            doc=d.get("doc", ""),
            return_type=d.get("return_type", "any"),
            is_readonly=bool(d.get("is_readonly", False)),
        )


def _camel_to_snake(name: str) -> str:
    s = re.sub(r"^Scp[A-Z][a-z0-9]*?", "", name)
    if not s:
        s = name
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return s.lower().strip("_")


def _clean_method_name(profile: GameProfile, group_name: str, raw_name: str) -> str:
    name = raw_name
    lo = name.lower()
    for pfx in profile.group_strip_prefixes.get(group_name, ()):
        if lo.startswith(pfx) and len(name) > len(pfx):
            name = name[len(pfx):]
            break
    if name in LUA_KEYWORDS:
        name = name + "_"
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
        name = "cmd_" + re.sub(r"[^A-Za-z0-9_]", "_", name)
    return name


def _is_foreign_wrapper(profile: GameProfile, group: int, wrapper_name: str) -> bool:
    lo = wrapper_name.lower()
    for pfx, owner in profile.foreign_prefix_owner.items():
        if lo.startswith(pfx):
            return owner != group
    return False


def _tagged_to_json(tv: TaggedValue) -> Dict[str, Any]:
    if tv.kind == ValueType.INT:
        return {"kind": "int", "value": tv.int_val}
    if tv.kind == ValueType.FLOAT:
        return {"kind": "float", "value": tv.float_val, "raw": tv.raw}
    if tv.kind == ValueType.STRING:
        return {"kind": "string", "value": tv.str_val}
    return {"kind": "raw", "value": tv.raw}


def analyze_thin_wrapper(fn: ScpFunction) -> Optional[Tuple[int, int, int, List[ArgSlotSpec]]]:
    """If fn is a strict keepName==1 single-CMD wrapper, return (g, c, cmd_argc, arg_map).

    arg_map[i] describes CMD argument i (0-based, matching Thread::Argument(i)),
    where arg_map[0] is the top-of-stack argument at CMD execution time.
    """
    if not fn.keep_name:
        return None
    allowed = {
        Opcode.PUSH_IMMEDIATE,
        Opcode.POP,
        Opcode.PUSH_LOCAL,
        Opcode.PUSH_ADDRESS,
        Opcode.RETURN,
        Opcode.COMMAND,
        Opcode.LINE,
        Opcode.POP_VALUES,
        Opcode.PUSH_REGISTER,
        Opcode.STORE_REGISTER,
    }
    cmd_insns = [ins for ins in fn.instructions if ins.opcode == Opcode.COMMAND]
    if len(cmd_insns) != 1:
        return None
    if any(ins.opcode not in allowed for ins in fn.instructions):
        return None

    sp = fn.param_count * 4
    stack: List[ArgSlotSpec] = [ArgSlotSpec("param", fn.param_count - 1 - i) for i in range(fn.param_count)]
    cmd_args: Optional[List[ArgSlotSpec]] = None
    cmd_g = cmd_c = cmd_argc = 0

    for ins in fn.instructions:
        op = ins.opcode
        if op == Opcode.LINE:
            continue
        if op == Opcode.PUSH_IMMEDIATE:
            tv = ins.value
            assert tv is not None
            if tv.kind == ValueType.INT:
                stack.append(ArgSlotSpec("int", tv.int_val))
            elif tv.kind == ValueType.FLOAT:
                stack.append(ArgSlotSpec("float", tv.float_val))
            elif tv.kind == ValueType.STRING:
                stack.append(ArgSlotSpec("string", tv.str_val))
            elif tv.kind == ValueType.RAW and tv.raw == 0:
                stack.append(ArgSlotSpec("void", 0))
            else:
                return None
            sp += 4
        elif op == Opcode.PUSH_LOCAL:
            addr = sp + ins.operand
            if addr < 0 or (addr % 4) != 0 or (addr // 4) >= len(stack):
                return None
            stack.append(stack[addr // 4])
            sp += 4
        elif op == Opcode.PUSH_ADDRESS:
            addr = sp + ins.operand
            if addr < 0 or (addr % 4) != 0 or (addr // 4) >= len(stack):
                return None
            base = stack[addr // 4]
            if base.kind != "param":
                return None
            stack.append(ArgSlotSpec("param", base.value))
            sp += 4
        elif op == Opcode.COMMAND:
            cmd_g, cmd_c, cmd_argc = ins.group, ins.command, ins.argc
            if len(stack) < cmd_argc:
                return None
            cmd_args = [stack[len(stack) - 1 - i] for i in range(cmd_argc)]
            if any(a.kind == "void" for a in cmd_args):
                return None
        elif op == Opcode.POP:
            if (ins.operand % 4) != 0:
                return None
            cnt = ins.operand // 4
            if cnt > len(stack):
                return None
            del stack[len(stack) - cnt:]
            sp -= ins.operand
        elif op == Opcode.POP_VALUES:
            cnt = ins.operand
            if cnt > len(stack):
                return None
            del stack[len(stack) - cnt:]
            sp -= cnt * 4
        elif op == Opcode.PUSH_REGISTER:
            if ins.operand != 0:
                return None
            stack.append(ArgSlotSpec("int", 0))
            sp += 4
        elif op == Opcode.STORE_REGISTER:
            if ins.operand != 0 or not stack:
                return None
            stack.pop()
            sp -= 4
        elif op == Opcode.RETURN:
            break

    if cmd_args is None:
        return None
    return (cmd_g, cmd_c, cmd_argc, cmd_args)


def _load_optional_docs(docs_json: Optional[str]) -> Dict[Tuple[int, int], Tuple[str, str]]:
    """Optionally load external command docs JSON: {"group:cmd": {"method": "...", "doc": "..."}}."""
    if not docs_json or not os.path.isfile(docs_json):
        return {}
    with open(docs_json, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    out: Dict[Tuple[int, int], Tuple[str, str]] = {}
    if isinstance(raw, dict):
        for key, val in raw.items():
            if ":" not in key:
                continue
            gs, cs = key.split(":", 1)
            if gs.isdigit() and cs.isdigit():
                if isinstance(val, str):
                    out[(int(gs), int(cs))] = ("", val)
                elif isinstance(val, dict):
                    out[(int(gs), int(cs))] = (str(val.get("method", "")), str(val.get("doc", "")))
    return out


class CommandRegistry:
    """Lookup table for canonical sora.<group>.<method> commands and specialized aliases."""

    def __init__(
        self,
        capacities: Dict[int, int],
        entries: List[CommandEntry],
        groups: Optional[Dict[int, str]] = None,
        profile: Optional[GameProfile] = None,
    ) -> None:
        self.profile = profile
        self.capacities = capacities
        if groups is not None:
            self.groups = dict(groups)
        elif profile is not None:
            self.groups = dict(profile.groups)
        else:
            self.groups = {e.group: e.group_name for e in entries}
        self.entries = entries
        self.by_full_name: Dict[str, CommandEntry] = {e.full_name: e for e in entries}
        self.by_wrapper_sig: Dict[Tuple[int, int, Tuple[Tuple[str, Any], ...]], CommandEntry] = {}
        self.by_gc_inline: Dict[Tuple[int, int], CommandEntry] = {}
        self._gc_semantics: Dict[Tuple[int, int], Tuple[str, bool]] = {}
        for e in entries:
            if not e.is_variadic:
                sig = (e.group, e.command, tuple((a.kind, a.value) for a in e.arg_map))
                self.by_wrapper_sig.setdefault(sig, e)
            if not e.is_alias:
                self.by_gc_inline.setdefault((e.group, e.command), e)
            if (e.group, e.command) not in self._gc_semantics:
                self._gc_semantics[(e.group, e.command)] = (e.return_type, e.is_readonly)

    def get_return_type(self, group: int, command: int) -> str:
        sem = self._gc_semantics.get((group, command))
        if sem is not None:
            return sem[0]
        if self.profile is not None:
            return self.profile.command_semantics.get((group, command), ("any", False))[0]
        return "any"

    def is_readonly(self, group: int, command: int) -> bool:
        sem = self._gc_semantics.get((group, command))
        if sem is not None:
            return sem[1]
        if self.profile is not None:
            return self.profile.command_semantics.get((group, command), ("any", False))[1]
        return False

    def lookup_wrapper(
        self, group: int, command: int, arg_map: List[ArgSlotSpec]
    ) -> Optional[CommandEntry]:
        sig = (group, command, tuple((a.kind, a.value) for a in arg_map))
        return self.by_wrapper_sig.get(sig)

    def lookup_inline(self, group: int, command: int) -> Optional[CommandEntry]:
        return self.by_gc_inline.get((group, command))

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        payload = {
            "version": 1,
            "groups": {str(k): v for k, v in sorted(self.groups.items())},
            "capacities": {str(k): v for k, v in sorted(self.capacities.items())},
            "commands": [e.to_dict() for e in self.entries],
        }
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")

    @staticmethod
    def load(path: str, profile: Optional[GameProfile] = None) -> "CommandRegistry":
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        groups = {int(k): str(v) for k, v in payload["groups"].items()}
        caps = {int(k): int(v) for k, v in payload["capacities"].items()}
        entries = [CommandEntry.from_dict(d) for d in payload["commands"]]
        if profile is None:
            sibling_game = os.path.join(os.path.dirname(os.path.abspath(path)), "game.json")
            if os.path.isfile(sibling_game):
                profile = GameProfile.load(sibling_game)
        return CommandRegistry(caps, entries, groups=groups, profile=profile)


def build_registry(
    game_dir: Optional[str] = None,
    dat_dir: Optional[str] = None,
    docs_json: Optional[str] = None,
    profile: Optional[GameProfile] = None,
) -> CommandRegistry:
    """Build CommandRegistry purely from #scp .dat wrappers using a GameProfile."""
    if profile is None:
        profile = load_game_profile(DEFAULT_GAME)
    capacities = dict(profile.capacities)
    ext_docs = _load_optional_docs(docs_json)

    obs_names: Dict[Tuple[int, int, Tuple[Tuple[str, Any], ...]], Counter] = defaultdict(Counter)
    obs_meta: Dict[
        Tuple[int, int, Tuple[Tuple[str, Any], ...]],
        Tuple[int, List[Dict[str, Any]], List[int], List[ArgSlotSpec]],
    ] = {}

    def process_dat(raw: bytes, label: str) -> None:
        if len(raw) < 20 or raw[:4] != b"#scp":
            return
        prog = parse_scp(raw, label)
        for fn in prog.functions:
            res = analyze_thin_wrapper(fn)
            if res is None:
                continue
            g, c, _argc, arg_map = res
            if g not in profile.groups or c >= capacities.get(g, 256):
                continue
            if _is_foreign_wrapper(profile, g, fn.name):
                continue
            sig = tuple((a.kind, a.value) for a in arg_map)
            key = (g, c, sig)
            obs_names[key][fn.name] += 1
            if key not in obs_meta:
                defs = [_tagged_to_json(d) for d in fn.defaults]
                obs_meta[key] = (fn.param_count, defs, list(fn.varout_params), arg_map)

    if dat_dir and os.path.isdir(dat_dir):
        for dp, _, fns in os.walk(dat_dir):
            for fn in sorted(fns):
                if fn.endswith(".dat"):
                    p = os.path.join(dp, fn)
                    with open(p, "rb") as fh:
                        process_dat(fh.read(), os.path.relpath(p, dat_dir))
    elif game_dir and os.path.isdir(game_dir):
        for rel_name, raw in iter_pac_entries(
            game_dir, prefix=profile.default_script_prefix, suffix=".dat"
        ):
            process_dat(raw, rel_name)

    entries: List[CommandEntry] = []
    used_method_names: Dict[int, set] = defaultdict(set)
    covered_gc: set = set()

    by_gc: Dict[Tuple[int, int], List[Tuple[Tuple[Tuple[str, Any], ...], str, int]]] = defaultdict(list)
    for (g, c, sig), cnt in obs_names.items():
        top_name, freq = cnt.most_common(1)[0]
        by_gc[(g, c)].append((sig, top_name, freq))

    gc_order = sorted(
        by_gc.items(),
        key=lambda kv: (-max(freq for _, _, freq in kv[1]), kv[0][0], kv[0][1]),
    )

    for (g, c), items in gc_order:
        gname = profile.groups[g]
        _ext_method, doc = ext_docs.get((g, c), ("", ""))

        def sort_key(it: Tuple[Tuple[Tuple[str, Any], ...], str, int]) -> Tuple[int, int, str]:
            sig, wname, freq = it
            pure = all(k == "param" for k, _ in sig)
            return (0 if pure else 1, -freq, wname)

        items.sort(key=sort_key)
        for idx, (sig, wname, _freq) in enumerate(items):
            pcnt, defs, varouts, arg_map = obs_meta[(g, c, sig)]
            pure = all(k == "param" for k, _ in sig)
            method = _clean_method_name(profile, gname, wname)
            if method in used_method_names[g]:
                cand = f"{method}_{c}"
                n = 2
                while cand in used_method_names[g]:
                    cand = f"{method}_{c}_{n}"
                    n += 1
                method = cand
            used_method_names[g].add(method)
            is_alias = (idx > 0) or (not pure)
            ret_type, readonly = profile.command_semantics.get((g, c), ("any", False))
            entries.append(
                CommandEntry(
                    group=g,
                    group_name=gname,
                    command=c,
                    method=method,
                    full_name=f"sora.{gname}.{method}",
                    wrapper_name=wname,
                    is_variadic=False,
                    is_alias=is_alias,
                    param_count=pcnt,
                    defaults=defs,
                    varout_params=varouts,
                    arg_map=arg_map,
                    doc=doc,
                    return_type=ret_type,
                    is_readonly=readonly,
                )
            )
            if not is_alias:
                covered_gc.add((g, c))

    for (g, c), method_name in sorted(profile.inline_canonical_names.items()):
        if (g, c) in covered_gc or g not in profile.groups:
            continue
        gname = profile.groups[g]
        _ext_method, doc = ext_docs.get((g, c), ("", ""))
        method = method_name
        if method in used_method_names[g]:
            method = f"{method}_{c}"
        used_method_names[g].add(method)
        ret_type, readonly = profile.command_semantics.get((g, c), ("any", False))
        entries.append(
            CommandEntry(
                group=g,
                group_name=gname,
                command=c,
                method=method,
                full_name=f"sora.{gname}.{method}",
                wrapper_name=f"{gname}_{method}",
                is_variadic=True,
                is_alias=False,
                param_count=0,
                defaults=[],
                varout_params=[],
                arg_map=[],
                doc=doc,
                return_type=ret_type,
                is_readonly=readonly,
            )
        )
        covered_gc.add((g, c))

    for (g, c), (ext_method, doc) in sorted(ext_docs.items()):
        if (g, c) in covered_gc or g not in profile.groups or c >= capacities.get(g, 256):
            continue
        if not ext_method:
            continue
        gname = profile.groups[g]
        method = _clean_method_name(profile, gname, _camel_to_snake(ext_method))
        if not method or method in used_method_names[g]:
            method = f"cmd_{c}"
        used_method_names[g].add(method)
        ret_type, readonly = profile.command_semantics.get((g, c), ("any", False))
        entries.append(
            CommandEntry(
                group=g,
                group_name=gname,
                command=c,
                method=method,
                full_name=f"sora.{gname}.{method}",
                wrapper_name="",
                is_variadic=True,
                is_alias=False,
                param_count=0,
                defaults=[],
                varout_params=[],
                arg_map=[],
                doc=doc,
                return_type=ret_type,
                is_readonly=readonly,
            )
        )

    entries.sort(key=lambda e: (e.group, e.command, 1 if e.is_alias else 0, e.method))
    return CommandRegistry(capacities, entries, groups=profile.groups, profile=profile)
