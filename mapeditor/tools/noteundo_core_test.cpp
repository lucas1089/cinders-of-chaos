// Test of the notes that go with a tool's undo step in the map editor: cindersnoteundo.h (patch 0106, O865). A fake
// map undo stack with the editor's rules (a push clears the redo stack, the oldest steps are trimmed at the limit,
// one edit operation more on each push, undo and redo, back to 0 on a load) drives the ledger: Ctrl+Z on the
// Teleport room's step takes its notes off, Ctrl+Y puts them back, other steps leave them, a new edit after an undo
// forgets the undone notes, trimmed steps shift the tags, a load clears them, the newest copy of a note goes first.

#include "cindersnoteundo.h"

#include <cstdio>
#include <string>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace U = cinders_noteundo;

// the map's undo stack as the editor keeps it
struct Stack {
    int undo = 0, redo = 0, limit = 100;
    int64_t ops = 0;
    void push(bool empty = false)
    {
        redo = 0;
        if (empty) return;
        ++ops;
        if (limit <= 0) return;
        ++undo;
        if (undo > limit) undo = limit;
    }
    bool doUndo()
    {
        if (undo <= 0) return false;
        --undo;
        ++redo;
        ++ops;
        return true;
    }
    bool doRedo()
    {
        if (redo <= 0) return false;
        --redo;
        ++undo;
        ++ops;
        return true;
    }
    void load() { undo = redo = 0, ops = 0; }
};

// the editor's side: the notes list and the hooks round undo, redo and the tool
struct Editor {
    Stack s;
    U::Ledger l;
    std::vector<U::Note> notes;
    void edit(bool empty = false)
    {
        U::sync(l, s.undo, s.redo, s.ops);
        s.push(empty);
    }
    // the Teleport room: one step, then its notes
    bool tool(const std::vector<U::Note> &add, bool empty = false)
    {
        U::sync(l, s.undo, s.redo, s.ops);
        s.push(empty);
        for (const U::Note &n : add) notes.push_back(n);
        return U::record(l, s.undo, s.redo, s.ops, add);
    }
    void undo()
    {
        U::sync(l, s.undo, s.redo, s.ops);
        const int tag = U::undoTag(l, s.undo);
        const bool ok = s.doUndo();
        if (ok && tag >= 0)
            for (const U::Note &n : l.tags[static_cast<size_t>(tag)].notes) {
                const int i = U::lastMatch(notes, n);
                if (i >= 0) notes.erase(notes.begin() + i);
            }
        U::afterUndo(l, tag, ok, s.undo, s.redo, s.ops);
    }
    void redo()
    {
        U::sync(l, s.undo, s.redo, s.ops);
        const int tag = U::redoTag(l, s.redo);
        const bool ok = s.doRedo();
        if (ok && tag >= 0)
            for (const U::Note &n : l.tags[static_cast<size_t>(tag)].notes) notes.push_back(n);
        U::afterRedo(l, tag, ok, s.undo, s.redo, s.ops);
    }
};

static U::Note note(const std::string &t, int x)
{
    U::Note n;
    n.text = t;
    n.colour = "#f2cc60";
    n.x = x;
    n.y = 200;
    n.z = 7;
    return n;
}

static std::vector<U::Note> room(int k)
{
    std::vector<U::Note> v;
    for (int i = 0; i < k; ++i) v.push_back(note("Teleport to Hunt " + std::to_string(i + 1), 100 + 2 * i));
    return v;
}

int main()
{
    // undo takes the room's notes with its teleports, redo puts them back
    {
        Editor e;
        e.edit();
        e.notes.push_back(note("my own note", 50));
        CHECK(e.tool(room(3)), "the room's step is tagged");
        CHECK(e.notes.size() == 4, "three notes written");
        e.undo();
        CHECK(e.notes.size() == 1 && e.notes[0].text == "my own note", "Ctrl+Z took the three notes, kept the own one");
        e.redo();
        CHECK(e.notes.size() == 4, "Ctrl+Y put them back");
        e.undo();
        e.undo();
        CHECK(e.notes.size() == 1, "an older step undone leaves the notes alone");
        e.redo();
        CHECK(e.notes.size() == 1, "the older step redone: no note");
        e.redo();
        CHECK(e.notes.size() == 4, "the room redone again");
        e.redo();
        CHECK(e.notes.size() == 4, "nothing to redo: nothing moves");
    }
    // steps after the room: the notes go only when the undo reaches the room's step
    {
        Editor e;
        e.tool(room(2));
        e.edit();
        e.edit();
        e.undo();
        e.undo();
        CHECK(e.notes.size() == 2, "two later steps undone, the notes stay");
        e.undo();
        CHECK(e.notes.empty(), "the room's step undone");
        e.undo();
        CHECK(e.notes.empty(), "nothing more to undo");
    }
    // an edit after the undo clears the redo stack: the undone notes are forgotten
    {
        Editor e;
        e.tool(room(2));
        e.undo();
        e.edit();
        U::sync(e.l, e.s.undo, e.s.redo, e.s.ops);
        CHECK(e.l.tags.empty(), "the undone tag went with the redo stack");
        e.redo();
        CHECK(e.notes.empty(), "no redo, no notes");
        e.undo();
        CHECK(e.notes.empty(), "the later edit undone: no note comes back");
    }
    // an empty push also clears the redo stack (the editor clears it before it looks at the step)
    {
        Editor e;
        e.tool(room(1));
        e.edit();
        e.undo();
        e.undo();
        e.edit(true);
        e.redo();
        CHECK(e.notes.empty(), "a cleared redo stack forgets the undone room");
        CHECK(e.l.tags.empty(), "no tag left");
    }
    // the tool pushed no step (nothing changed on the map): its notes stay, no tag
    {
        Editor e;
        e.edit();
        CHECK(!e.tool(room(2), true), "no step, no tag");
        e.undo();
        CHECK(e.notes.size() == 2, "the earlier step undone, the notes kept");
        CHECK(!e.tool({}), "no note, no tag");
    }
    // trimmed oldest steps shift the tag down; a tag trimmed off goes
    {
        Editor e;
        e.s.limit = 3;
        e.edit();
        e.tool(room(2));
        e.edit();
        e.edit();
        U::sync(e.l, e.s.undo, e.s.redo, e.s.ops);
        CHECK(e.l.tags.size() == 1 && e.l.tags[0].depth == 1, "two steps trimmed: the room is the oldest step");
        e.undo();
        e.undo();
        CHECK(e.notes.size() == 2, "two undos, the room still done");
        e.undo();
        CHECK(e.notes.empty(), "the third undo takes the room");
        e.redo();
        e.edit();
        e.edit();
        e.edit();
        U::sync(e.l, e.s.undo, e.s.redo, e.s.ops);
        CHECK(e.l.tags.empty(), "the room trimmed off the stack");
        CHECK(e.notes.size() == 2, "its notes stay on the map's list");
    }
    // no undo history (limit 0): nothing to tag
    {
        Editor e;
        e.s.limit = 0;
        CHECK(!e.tool(room(1)), "no undo stack, no tag");
    }
    // a map loaded: the counts go back, the ledger forgets
    {
        Editor e;
        e.edit();
        e.edit();
        e.tool(room(2));
        e.s.load();
        e.notes.clear();
        e.edit();
        U::sync(e.l, e.s.undo, e.s.redo, e.s.ops);
        CHECK(e.l.tags.empty(), "a load clears the tags");
        e.undo();
        CHECK(e.notes.empty(), "the new map's undo moves no note");
    }
    // two rooms, undone in turn and redone
    {
        Editor e;
        e.tool(room(2));
        std::vector<U::Note> b{note("Teleport to Crypt", 300)};
        e.tool(b);
        e.undo();
        CHECK(e.notes.size() == 2 && e.notes[1].text == "Teleport to Hunt 2", "the second room's note went");
        e.undo();
        CHECK(e.notes.empty(), "the first room's notes went");
        e.redo();
        e.redo();
        CHECK(e.notes.size() == 3 && e.notes[2].text == "Teleport to Crypt", "both back in order");
    }
    // the newest copy goes first; a note the user deleted is not missed
    {
        std::vector<U::Note> list{note("A", 1), note("B", 2), note("A", 1)};
        CHECK(U::lastMatch(list, note("A", 1)) == 2, "the newest copy");
        CHECK(U::lastMatch(list, note("A", 2)) == -1, "another place is another note");
        U::Note other = note("B", 2);
        other.colour = "#ffffff";
        CHECK(U::lastMatch(list, other) == -1, "another colour is another note");
        Editor e;
        e.tool(room(2));
        e.notes.erase(e.notes.begin());
        e.undo();
        CHECK(e.notes.empty(), "the note the user deleted is skipped, the other goes");
    }
    // the tag list keeps the newest kMaxTags
    {
        Editor e;
        e.s.limit = 1000;
        for (size_t i = 0; i < U::kMaxTags + 5; ++i) e.tool(room(1));
        CHECK(e.l.tags.size() == U::kMaxTags, "at most kMaxTags tags");
        CHECK(e.l.tags.front().depth == 6, "the oldest dropped");
    }

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("noteundo core: all checks passed\n");
    return 0;
}
