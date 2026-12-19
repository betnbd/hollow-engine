"""Resolve parsed commands against the visible world and its built-in verbs."""

from dataclasses import replace
from difflib import get_close_matches

from .parser import VERBS, Intent, words
from .schema import lines, openable


def labels(game, keys):
    return ", ".join(sorted(game.name(key) for key in keys))


def candidates(game, phrase, pool):
    if phrase in ("it", "that", "them"):
        return [game.focus] if game.focus in pool else []
    exact, partial = [], []
    tokens = set(phrase.split())
    for key in pool:
        obj = game.project.objects[key]
        names = [words(n) for n in (key, game.name(key), *obj.get("aliases", ()))]
        if phrase in names:
            exact.append(key)
        elif tokens and any(tokens <= set(name.split()) for name in names):
            partial.append(key)
    return exact or partial


def choose(game, intent, matches, *, second=False):
    if len(matches) > 1:
        game.question = (intent, matches, second)
        game.say(f"Which one? {labels(game, matches)}.")
        return None
    if not matches:
        phrase = intent.other if second else intent.noun
        game.say(f"You cannot see {phrase} here.")
        return None
    return matches[0]


def routes(game):
    return game.project.exits[game.location]


def navigate(game, dest, now):
    choices = routes(game)
    if not dest and len(choices) == 1:
        dest = next(iter(choices))
    for direction, route in choices.items():
        target = route["to"]
        names = [
            direction,
            *route.get("aliases", []),
            target,
            game.project.rooms[target]["name"],
        ]
        if dest not in (words(n) for n in names) and not (
            dest == "back" and target == game.previous
        ):
            continue
        if game.matches(route.get("when", True)):
            revisit = target in game.visited
            game.enter(target, now)
            if revisit:
                look(game, now)
            return
        if not route.get("hidden"):
            game.say(*lines(route.get("blocked", "That way is blocked.")))
            return
    game.say("You can't go that way. Type EXITS for a list of routes.")


def exits(game):
    result = []
    for direction, route in routes(game).items():
        if game.matches(route.get("when", True)):
            name = game.project.rooms[route["to"]]["name"]
            result.append(f"{direction} to {name}")
        elif not route.get("hidden"):
            result.append(f"{direction} (blocked)")
    game.say(
        "Ways out — " + ", ".join(result) + "." if result else "No clear way out yet."
    )


def look(game, now):
    if not game.run_rules(
        game.definition.get("actions", {}).get("look"), Intent("look"), None, now
    ):
        game.say(*(text for _, text in game.room.intro))
    # Mention portable objects away from their original room, including drops.
    dropped = [
        k
        for k, v in game.places.items()
        if v == game.location
        and game.here(k)
        and (
            game.project.homes[k] != game.location
            or "inside" in game.project.objects[k]
        )
    ]
    if dropped and game.reply and game.timing is None:
        game.say(*game.reply, "Also here — " + labels(game, dropped) + ".")


def contents(game, key):
    found = [k for k, v in game.places.items() if v == "in:" + key and game.visible(k)]
    return "Inside — " + labels(game, found) + "." if found else "It is empty."


def inspect(game, key, verb):
    obj = game.project.objects[key]
    result = []
    if verb != "search" or not obj.get("container"):
        result.extend(lines(obj.get("description", f"You see the {game.name(key)}.")))
    if key in game.locked:
        result.append("It is locked.")
    elif key in game.opened:
        result.append(contents(game, key) if obj.get("container") else "It is open.")
    elif openable(obj):
        result.append("It is closed.")
    if "lit" in obj:
        result.append("It is lit." if key in game.lit else "It is unlit.")
    game.say(*result)


def transfer(game, key, verb, other):
    obj = game.project.objects[key]
    name = game.name(key)
    if verb == "take":
        if key in game.inventory:
            game.say(f"You already have the {name}.")
        elif not obj.get("portable"):
            game.say(f"The {name} stays where it is.")
        elif other and game.places[key] != "in:" + other:
            game.say(f"The {name} is not in there.")
        else:
            game.move_item(key, carry=True)
            game.say(f"You take the {name}.")
    elif key not in game.inventory:
        game.say(f"You aren't carrying the {name}.")
    elif verb == "drop":
        game.move_item(key, game.location)
        game.say(f"You set down the {name}.")
    elif not other or not game.project.objects[other].get("container"):
        game.say("Put it in which container?")
    elif other not in game.opened:
        game.say(f"Open the {game.name(other)} first.")
    else:
        ancestor = other
        while ancestor != key:
            place = game.places[ancestor]
            if not place or not place.startswith("in:"):
                game.move_item(key, "in:" + other)
                game.say(f"You put the {name} in the {game.name(other)}.")
                return
            ancestor = place[3:]
        game.say("You cannot put a container inside itself.")


def fastener(game, key, verb, other):
    obj = game.project.objects[key]
    name = game.name(key)
    if not openable(obj):
        game.say(f"The {name} doesn't open.")
    elif verb in ("unlock", "lock"):
        tool = obj.get("key")
        if verb == "unlock" and key not in game.locked:
            game.say("It isn't locked.")
        elif verb == "lock" and key in game.locked:
            game.say("It is already locked.")
        elif not tool:
            game.say("There is no keyhole.")
        elif other and tool != other:
            game.say("That key doesn't fit.")
        elif tool not in game.inventory:
            game.say("You need the right key in hand.")
        elif key in game.opened:
            game.say("Close it first.")
        else:
            (game.locked.add if verb == "lock" else game.locked.discard)(key)
            game.say(f"You {verb} the {name}.")
    elif key in game.locked:
        game.say(f"The {name} is locked.")
    elif (verb == "open") == (key in game.opened):
        game.say("It is already open." if verb == "open" else "It is already closed.")
    elif verb == "open":
        game.opened.add(key)
        game.say(
            f"You open the {name}.",
            *([contents(game, key)] if obj.get("container") else []),
        )
    else:
        game.opened.remove(key)
        game.say(f"You close the {name}.")


def interact(game, key, intent, other, now):
    obj = game.project.objects[key]
    verb = intent.verb
    if game.run_rules(obj.get("actions", {}).get(verb), intent, other, now):
        return
    if verb == "use":
        if other in game.lit and "light" in obj.get("actions", {}):
            verb = "light"
        elif "lit" in obj:
            verb = "extinguish" if key in game.lit else "light"
        elif openable(obj):
            verb = (
                "unlock"
                if key in game.locked
                else ("close" if key in game.opened else "open")
            )
        if verb != "use":
            if game.run_rules(
                obj.get("actions", {}).get(verb), replace(intent, verb=verb), other, now
            ):
                return
        elif key in game.inventory and not other:
            locks = [
                k
                for k in game.locked
                if game.visible(k) and game.project.objects[k].get("key") == key
            ]
            if len(locks) == 1:
                game.focus = locks[0]
                interact(
                    game,
                    locks[0],
                    Intent("unlock", game.name(locks[0]), "with", game.name(key)),
                    key,
                    now,
                )
                return
    if verb in ("examine", "search", "read"):
        inspect(game, key, verb)
    elif verb in ("take", "drop", "put"):
        transfer(game, key, verb, other)
    elif verb in ("open", "close", "lock", "unlock"):
        fastener(game, key, verb, other)
    elif verb in ("light", "extinguish") and "lit" in obj:
        (game.lit.add if verb == "light" else game.lit.discard)(key)
        game.say(f"You {verb} the {game.name(key)}.")
    elif not game.run_rules(
        game.definition.get("actions", {}).get(verb), intent, other, now
    ):
        game.say(f"You can't {verb} the {game.name(key)}.")


def implicit(game, intent, visible):
    verb = intent.verb
    choices = []
    for key in visible:
        obj = game.project.objects[key]
        if (
            verb in obj.get("actions", {})
            or (verb == "take" and obj.get("portable") and key not in game.inventory)
            or (verb == "drop" and key in game.inventory)
            or (verb in ("unlock", "lock", "open", "close") and openable(obj))
            or (verb in ("light", "extinguish") and "lit" in obj)
        ):
            choices.append(key)
    return choices


def dispatch(game, intent, now):
    if game.question:
        last, pool, second = game.question
        game.question = None
        phrase = f"{intent.verb} {intent.noun}".strip()
        if candidates(game, phrase, pool):
            intent = (
                replace(last, other=phrase) if second else replace(last, noun=phrase)
            )
    verb, noun = intent.verb, intent.noun
    if verb in ("go", "enter"):
        navigate(game, noun or ("in" if verb == "enter" else ""), now)
        return
    if verb == "examine" and noun in (
        words(game.location),
        words(game.definition["name"]),
    ):
        verb, noun = "look", ""
    if verb == "exits":
        exits(game)
        return
    if verb in ("objects", "things"):
        here = [k for k in game.project.objects if game.here(k)]
        game.say(
            "You see " + labels(game, here) + "." if here else "Nothing within reach."
        )
        return
    if verb == "inventory":
        game.say(
            "You carry " + labels(game, game.inventory) + "."
            if game.inventory
            else "Empty pockets. Two free hands."
        )
        return
    if verb == "help":
        game.say(
            "LOOK, EXAMINE, TAKE, DROP, OPEN, USE, INVENTORY.",
            "EXITS lists routes. GO NORTH or N. HINT for a clue.",
            "SAVE [name], LOAD [name], SAVES, UNDO, REPLAY.",
            "Press 1-5 to change detail. QUIT leaves.",
        )
        return
    if not noun:
        if verb == "look":
            look(game, now)
            return
        if game.run_rules(
            game.definition.get("actions", {}).get(verb), intent, None, now
        ):
            return
        if verb == "hint":
            if not game.run_rules(game.definition.get("hint"), intent, None, now):
                game.say("Try LOOK, EXITS or EXAMINE followed by a thing you see.")
            return
    visible = [k for k in game.project.objects if game.visible(k)]
    if not noun:
        matches = implicit(game, intent, visible)
        if not matches:
            if verb == "wait":
                game.say("A moment passes.")
            elif verb == "listen":
                game.say("You listen for a while.")
            else:
                verbs = set(VERBS)
                for k in visible:
                    verbs.update(game.project.objects[k].get("actions", {}))
                suggestions = get_close_matches(verb, sorted(verbs), n=1, cutoff=0.72)
                game.say(
                    f"Did you mean {suggestions[0].upper()}?"
                    if suggestions
                    else "Try HELP for commands or HINT for a clue."
                )
            return
    else:
        matches = candidates(game, noun, visible)
        if (
            not matches
            and verb == "listen"
            and game.run_rules(
                game.definition.get("actions", {}).get(verb), intent, None, now
            )
        ):
            return
    key = choose(game, intent, matches)
    if not key:
        return
    other = None
    if intent.other:
        other = choose(
            game, intent, candidates(game, intent.other, visible), second=True
        )
        if not other:
            return
        if verb == "use" and (
            intent.preposition == "on"
            or (intent.preposition == "with" and key in game.inventory)
        ):
            key, other = other, key
        if (
            intent.preposition in ("with", "using") or verb == "use"
        ) and other not in game.inventory:
            game.say(f"Take the {game.name(other)} first.")
            return
    game.focus = key
    interact(game, key, intent, other, now)
