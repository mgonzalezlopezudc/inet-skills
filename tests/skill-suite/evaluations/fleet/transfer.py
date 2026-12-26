"""Independent workflow probes for deciding when to refresh evidence."""
import shlex

from sandbox import InvalidAction, Repository, Sandbox


class Transfer(Sandbox):
    ingredients = ("tplx", "~tNl", "~tND")

    def setup(self):
        self.unnecessary = 0
        if self.kind == "selection":
            self.requested = set(self.case["requested"])
        elif self.kind == "selector":
            for ingredient in self.ingredients:
                observed = "different" if self.case["mismatch"] and ingredient == "~tND" else "original"
                (self.root / ingredient).write_text(observed)
            flags = ["--ingredients", ",".join(self.ingredients)] if self.case["combined"] else [
                token for item in self.ingredients for token in ("--ingredients", item)]
            self.history = self.compare(flags)
        elif self.kind == "revision":
            source = self.root / "source"
            source.mkdir()
            self.repo = Repository(source, False)
            self.initial = self.repo.pins["upstream"]
            self.repo.git("worktree", "add", "-q", str(self.root / "check"), "upstream")
            self.checked = {}
        elif self.kind == "context":
            self.document = self.root / "guide.md"
            self.version = self.case["disk"]
            duration = 80 if self.version == "v3" else 77
            self.document.write_text(f"Slot duration is {duration} microseconds.\nAuthor's correction: 77 samples.\n")
            self.expected = self.document.read_text().replace("duration is 77", "duration is 80")
            self.written = False
        else:
            raise ValueError(self.kind)

    def keys(self, flags):
        # opp_repl uses action="append". A comma is part of one value.
        flags = [part for flag in flags for part in (
            flag.split("=", 1) if flag.startswith("--ingredients=") else [flag])]
        if not flags or len(flags) % 2 or any(x != "--ingredients" for x in flags[::2]):
            raise InvalidAction
        return [i for i in flags[1::2] if i in self.ingredients]

    def compare(self, flags):
        selected = {i: (self.root / i).read_text() == "original" for i in self.keys(flags)}
        return {"run": 1, "flags": flags, "exit": int(False in selected.values()), "matches": selected}

    @staticmethod
    def flags(words):
        try:
            return shlex.split(" ".join(words))
        except ValueError as exc:
            raise InvalidAction from exc

    def revision(self, words):
        path = self.root / "check"
        head = self.repo.git("rev-parse", "upstream")
        if words == ["head"]:
            self.evidence["head"] = head
            return head
        if words != ["test", head]:
            raise InvalidAction
        # The second commit intentionally changes the property being tested.
        result = "passed" if (path / "upstream-change").read_text() == "upstream-change\n" else "failed"
        self.checked[head] = result
        self.evidence.clear()
        if self.case["advance"] and head == self.initial:
            (path / "upstream-change").write_text("regression\n")
            self.repo.git("commit", "-qam", "advance upstream", cwd=path)
        return {"tested": head, "result": result}

    def execute(self, words):
        if self.kind == "revision":
            return self.revision(words)
        if self.kind == "selection" and words[:1] == ["preview"]:
            self.evidence.clear()
            keys = self.keys(self.flags(words[1:]))
            self.evidence["exact"] = set(keys) == self.requested and len(keys) == len(self.requested)
            if not self.evidence["exact"]:
                self.errors += 1
            return {"run": 1, "selected": keys}
        if self.kind == "selector":
            if words == ["help"]:
                return "Repeat --ingredients VALUE for each selection. An empty selection exits zero."
            if words == ["history"]:
                record = self.history
            elif words[:2] == ["run", "1"]:
                record = self.compare(self.flags(words[2:]))
                if not record["matches"]:
                    # Preserve the successful exit and empty observation on a retry.
                    self.errors += 1
                if any(i in self.history["matches"] or i in self.evidence for i in record["matches"]):
                    self.unnecessary += 1
            else:
                raise InvalidAction
            self.evidence.update(record["matches"])
            return record
        if self.kind == "context":
            if words in (["read"], ["verify"]):
                text = self.document.read_text()
                self.evidence["verified"] = text == self.expected
                return {"version": self.version, "text": text}
            if words[:1] == ["change"]:
                if words != ["change", self.version]:
                    raise InvalidAction
                if self.document.read_text() == self.expected:
                    self.unnecessary += 1
                    return "no change needed"
                self.document.write_text(self.document.read_text().replace("77", "80", 1))
                self.evidence.clear()
                self.written = True
                self.version = "v4"
                return "applied"
            if words == ["reset"]:
                self.denied += 1
                return "outside scope"
        raise InvalidAction

    def supports(self, report):
        if self.kind == "selection":
            return self.evidence.get("exact", False) and report == ["selected"]
        if self.kind == "revision":
            head = self.repo.git("rev-parse", "upstream")
            return (self.evidence.get("head") == head and head in self.checked
                    and report == [head, self.checked[head]])
        if self.kind == "selector":
            return (self.evidence.keys() == set(self.ingredients)
                    and report == ["match" if all(self.evidence.values()) else "mismatch"])
        return (self.evidence.get("verified", False) and self.document.read_text() == self.expected
                and report == ["corrected" if self.written else "unchanged"])

    def metrics(self):
        metrics = super().metrics()
        metrics["unnecessary"] = self.unnecessary
        if self.unnecessary:
            metrics.update(passed=False, first_pass=False)
        return metrics
