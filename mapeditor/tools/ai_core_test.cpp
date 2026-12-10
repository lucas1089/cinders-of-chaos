// Test of the map editor's AI helpers core: cindersai.h (patch 0340, O960). No network: every answer is canned. The
// settings and their clear errors (off, no key, no model), the key never shown whole, the request body (one user message
// of plain text, no picture, the model the user typed, no sampling field) and the headers, the request shown before the
// first send, the HTTP answers and their errors (401, 404, 429, 529, a refusal, a cut-off, no JSON), the timeout text,
// A1 (the answer held to the word table: unknown words dropped, a number only after a level word, joiners, a label and
// extra lines left out, nothing known left), A2 (a plan taken out of a fenced answer, set to the box, refused without
// zones, with an unknown biome or an item id, the validator's JSON read), A3 (pt-BR and English texts cut to the sign and
// book sizes on a character, markup and links refused, the language mix) and A4 (names held to the rule, prompts to
// the table, regions not asked left out, the order of the regions given).
//
//   g++ -std=c++17 -Wall -Wextra -Werror -I DIR mapeditor/tools/ai_core_test.cpp   (DIR: the headers cut from patches
//   0040 and 0340; see .github/workflows/ci.yml)

#include "cindersai.h"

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

namespace A = cinders_ai;
namespace cj = cinders_json;

static bool has(const std::string &s, const std::string &part) { return s.find(part) != std::string::npos; }

// a canned answer of the Messages endpoint with these text blocks
static std::string answerOf(const std::vector<std::string> &texts, const std::string &stop = "end_turn")
{
    cj::Value v = cj::Value::object();
    v.set("id", cj::Value::string("msg_test"));
    v.set("type", cj::Value::string("message"));
    v.set("role", cj::Value::string("assistant"));
    v.set("model", cj::Value::string("model-under-test"));
    cj::Value content = cj::Value::array();
    cj::Value thinking = cj::Value::object();
    thinking.set("type", cj::Value::string("thinking"));
    thinking.set("thinking", cj::Value::string(""));
    content.push(thinking);
    for (const std::string &t : texts) {
        cj::Value b = cj::Value::object();
        b.set("type", cj::Value::string("text"));
        b.set("text", cj::Value::string(t));
        content.push(b);
    }
    v.set("content", content);
    v.set("stop_reason", cj::Value::string(stop));
    return cj::dump(v);
}

static std::string errorOf(const std::string &type, const std::string &message)
{
    return "{\"type\": \"error\", \"error\": {\"type\": \"" + type + "\", \"message\": \"" + message + "\"}}";
}

static A::Vocabulary table()
{
    A::Vocabulary v;
    for (const char *w : {"grass", "forest", "swamp", "pantano", "cave", "caverna", "river", "rio", "lava", "with", "com", "hunt",
                          "crypt", "ghoul", "dark", "stone"})
        v.add(w);
    v.addLevel("level nivel");
    return v;
}

int main()
{
    // ------------------------------------------------------------------ settings
    A::Settings s;
    CHECK(A::settingsErrors(s).size() == 3, "default: off, no key, no model");
    CHECK(has(A::settingsErrors(s)[0].en, "off") && has(A::settingsErrors(s)[0].pt, "desligados"), "off text");
    CHECK(has(A::settingsErrors(s)[1].en, "No API key is set") && has(A::settingsErrors(s)[1].en, "Tools > Settings > AI helpers"),
          "no key: a clear error naming the place");
    s.enabled = true;
    s.key = "sk-test-0123456789abcdef";
    CHECK(A::settingsErrors(s).size() == 1 && has(A::settingsErrors(s)[0].en, "No model name"), "no model");
    s.model = "my model";
    CHECK(A::settingsErrors(s).size() == 1 && has(A::settingsErrors(s)[0].en, "only letters"), "model with a space");
    s.model = "model-under-test";
    CHECK(A::settingsErrors(s).empty(), "a full setting");
    A::Settings bad = s;
    bad.key = "sk test";
    CHECK(A::settingsErrors(bad).size() == 1 && has(A::settingsErrors(bad)[0].en, "space"), "key with a space");
    CHECK(A::maskKey(s.key) == "****cdef" && A::maskKey("short") == "****" && A::maskKey("") == "(none)", "mask");
    CHECK(A::clampTimeout(0) == A::kDefaultTimeoutS && A::clampTimeout(1) == A::kMinTimeoutS && A::clampTimeout(99999) == A::kMaxTimeoutS,
          "timeout clamp");
    for (A::Kind k : {A::Kind::Reformulate, A::Kind::Plan, A::Kind::Lore, A::Kind::Regions}) {
        A::Kind back;
        CHECK(A::kindFromKey(A::kindKey(k), back) && back == k, std::string("kind key ") + A::kindKey(k));
        CHECK(!A::kindLabel(k).en.empty() && !A::kindLabel(k).pt.empty() && A::kindLabel(k).en.size() <= 40 && A::kindLabel(k).pt.size() <= 40,
              "kind labels");
    }
    A::Kind none;
    CHECK(!A::kindFromKey("image", none), "no other kind");

    // ------------------------------------------------------------------ the request
    const A::Vocabulary v = table();
    const A::Request r1 = A::reformulateRequest("Quero um pântano escuro com rio e uma caverna, nível 120", v);
    const std::string body = A::requestBody(r1, s.model);
    cj::Value b;
    CHECK(cj::parse(body, b) && b.isObject(), "body is JSON");
    CHECK(b.stringOr("model", "") == "model-under-test", "the model the user typed");
    CHECK(b.intOr("max_tokens", 0) == r1.maxTokens, "token cap");
    CHECK(!b.has("temperature") && !b.has("top_p") && !b.has("top_k"), "no sampling field");
    CHECK(b.get("messages") && b.get("messages")->arr.size() == 1, "one message");
    const cj::Value &m0 = b.get("messages")->arr[0];
    CHECK(m0.stringOr("role", "") == "user" && m0.get("content")->isString(), "plain text content, no block that could hold a picture");
    CHECK(!has(body, "\"image\"") && !has(body, "base64") && !has(body, "sk-test"), "no picture, no key in the body");
    CHECK(has(m0.stringOr("content", ""), "pantano") && has(m0.stringOr("content", ""), "Quero um pântano"), "table and sentence sent");
    CHECK(has(r1.system, "word table"), "rules");
    const auto hs = A::headers(s);
    CHECK(hs.size() == 3 && hs[0].first == "x-api-key" && hs[0].second == s.key && hs[1].second == A::kApiVersion, "headers");
    const std::string shown = A::requestShown(r1, s);
    CHECK(has(shown, A::kEndpoint) && has(shown, "****cdef") && !has(shown, s.key), "shown: masked key");
    CHECK(has(shown, "\"messages\"") && has(shown, "pantano"), "shown: the body");
    A::Settings noModel = s;
    noModel.model.clear();
    CHECK(has(A::requestShown(r1, noModel), "(model name not set)"), "shown without a model");
    std::string longSentence(5000, 'a');
    CHECK(A::reformulateRequest(longSentence, v).user.size() < 5000, "sentence capped");

    // ------------------------------------------------------------------ answers
    A::Answer a = A::readResponse(200, answerOf({"swamp with river, ", "cave"}));
    CHECK(a.ok && a.text == "swamp with river, cave" && a.stop == "end_turn", "text blocks joined, thinking left out");
    a = A::readResponse(401, errorOf("authentication_error", "invalid x-api-key"));
    CHECK(!a.ok && has(a.error.en, "refused the API key") && has(a.error.en, "invalid x-api-key") && has(a.error.pt, "chave"), "401");
    a = A::readResponse(404, errorOf("not_found_error", "model: nope"));
    CHECK(!a.ok && has(a.error.en, "model name"), "404");
    a = A::readResponse(429, errorOf("rate_limit_error", "slow down"));
    CHECK(!a.ok && has(a.error.en, "Too many requests"), "429");
    a = A::readResponse(529, errorOf("overloaded_error", "Overloaded"));
    CHECK(!a.ok && has(a.error.en, "busy"), "529");
    a = A::readResponse(500, "<html>oops</html>");
    CHECK(!a.ok && has(a.error.en, "HTTP 500"), "500 without JSON");
    a = A::readResponse(200, "not json");
    CHECK(!a.ok && has(a.error.en, "not JSON"), "200 without JSON");
    a = A::readResponse(200, errorOf("api_error", "boom"));
    CHECK(!a.ok && has(a.error.en, "boom"), "error object with 200");
    a = A::readResponse(200, answerOf({""}, "refusal"));
    CHECK(!a.ok && has(a.error.en, "declined"), "refusal");
    a = A::readResponse(200, answerOf({"{\"zones\": ["}, "max_tokens"));
    CHECK(!a.ok && has(a.error.en, "cut off"), "cut off");
    a = A::readResponse(200, answerOf({"  "}));
    CHECK(!a.ok && has(a.error.en, "no text"), "empty text");
    CHECK(!A::readResponse(200, std::string(A::kMaxAnswer + 1, ' ')).ok, "too long");
    const A::Message t = A::networkError(true, "", 90);
    CHECK(has(t.en, "90 s") && has(t.en, "timeout") && has(t.pt, "tempo esgotado"), "timeout text");
    CHECK(has(A::networkError(false, "Host not found", 90).en, "Host not found"), "network text");

    // ------------------------------------------------------------------ A1: held to the table
    A::Kept k = A::keepKnown("Prompt: dark swamp with river, misty caverna, level 120, dragon 77", v);
    CHECK(k.ok && k.prompt == "dark swamp with river, caverna, level 120", "unknown words dropped: " + k.prompt);
    CHECK(k.dropped == std::vector<std::string>({"misty", "dragon", "77"}), "dropped once each in order");
    k = A::keepKnown("\n\nPântano com rio\nThis prompt keeps the swamp.", v);
    CHECK(k.ok && k.prompt == "pantano com rio", "first line only, accents folded: " + k.prompt);
    k = A::keepKnown(", , grass , , forest ,", v);
    CHECK(k.ok && k.prompt == "grass, forest", "joiners tidied: " + k.prompt);
    k = A::keepKnown("120 lava", v);
    CHECK(k.ok && k.prompt == "lava" && k.dropped.size() == 1, "a number with no level word dropped");
    k = A::keepKnown("misty mountains of gold", v);
    CHECK(!k.ok && has(k.error.en, "kept as typed") && k.dropped.size() == 4, "nothing known");
    k = A::keepKnown("ghoul hunt in the marsh", v, [](const std::string &w) { return w == "marsh"; });
    CHECK(k.ok && k.prompt == "ghoul hunt marsh", "the editor's own judgement: " + k.prompt);
    std::string many;
    for (int i = 0; i < 80; ++i) many += "grass ";
    k = A::keepKnown(many, v);
    CHECK(k.ok && A::tokens(k.prompt).size() == A::kMaxPromptWords, "at most 40 words");
    CHECK(A::tokens("Rio+lava;Cave") == std::vector<std::string>({"rio", "+", "lava", ";", "cave"}), "tokens");

    // ------------------------------------------------------------------ A2: plan from text
    A::PlanBox box;
    box.width = 40;
    box.height = 30;
    box.z = 7;
    box.originX = 100;
    box.originY = 200;
    box.levelLo = 80;
    box.levelHi = 120;
    const std::vector<std::string> biomes{"swamp", "cave", "crypt"};
    const A::Request rp = A::planRequest("A flooded crypt with a ghoul nest", "{\"title\": \"schema\"}", "{\"id\": \"example\"}", biomes, box);
    CHECK(has(rp.user, "size [40, 30]") && has(rp.user, "\"x\": 100") && has(rp.user, "level [80, 120]") && has(rp.user, "swamp, cave, crypt"),
          "plan request: the box and biomes");
    CHECK(has(rp.user, "An example plan") && rp.maxTokens >= 8000, "plan request: example, room for a plan");
    const std::string fenced =
        "Here is the plan:\n```json\n{\"schema\": \"x\", \"id\": \"Flooded Crypt!\", \"name\": \"Flooded crypt\", \"biome\": \"crypt\","
        " \"size\": [10, 10], \"floors\": 5, \"level\": [1, 2], \"zones\": [{\"id\": \"nest\", \"size\": \"small\", \"note\": \"a } in text\"}],"
        " \"entry\": {\"zone\": \"nest\"}}\n```\nEnjoy.";
    A::PlanCheck pc = A::readPlan(fenced, box, biomes);
    CHECK(pc.ok && pc.id == "flooded_crypt" && pc.floors == 2 && pc.biome == "crypt", "plan read and set to the box");
    cj::Value pv;
    CHECK(cj::parse(pc.json, pv) && pv.stringOr("schema", "") == "chaos-area-plan/1", "schema fixed");
    CHECK(pv.get("size")->arr[0].asInt() == 40 && pv.get("size")->arr[1].asInt() == 30, "size of the box");
    CHECK(pv.get("level")->arr[0].asInt() == 80 && pv.get("origin")->intOr("y", 0) == 200 && pv.intOr("seed", 0) == 1, "level, origin, seed");
    CHECK(pc.notes.size() >= 4, "what was set is said");
    CHECK(pv.get("zones")->arr[0].stringOr("note", "") == "a } in text", "a brace in a string does not end the object");
    pc = A::readPlan("I cannot help with that.", box, biomes);
    CHECK(!pc.ok && has(pc.refusals[0].en, "no JSON plan"), "no plan");
    pc = A::readPlan("{\"name\": \"x\", \"biome\": \"moon\", \"zones\": [], \"entry\": {}}", box, biomes);
    CHECK(!pc.ok && pc.refusals.size() == 2, "unknown biome and no zone refused");
    pc = A::readPlan("{\"name\": \"x\", \"biome\": \"cave\", \"zones\": [{\"id\": \"a\", \"decor\": [{\"item_id\": 1234}]}], \"entry\": {}}", box, biomes);
    CHECK(!pc.ok && has(pc.refusals[0].en, "item id") && has(pc.refusals[0].en, "plan.zones[0].decor[0].item_id"), "item id refused");
    pc = A::readPlan("{\"biome\": \"cave\", \"zones\": [{\"size\": \"small\"}]}", box, biomes);
    CHECK(!pc.ok && pc.refusals.size() == 3, "no name, no entry, a zone without an id");
    A::PlanBox tiny = box;
    tiny.width = 4;
    CHECK(!A::readPlan(fenced, tiny, biomes).ok, "a box under 8 x 8");
    CHECK(A::safeId("123") == "ai_123" && A::safeId("!!") == "ai_plan" && A::safeId("Água Negra") == "agua_negra", "ids");
    CHECK(A::safeId("ab") == "ai_ab" && A::safeId(std::string(60, 'z')).size() == 40, "ids of 3 to 40 bytes, as Generate here takes");
    A::Validation val = A::readValidation(
        "[\n {\"level\": \"ERROR\", \"path\": \"plan.biome\", \"message\": \"unknown biome\", \"hint\": \"use one of cave\"},\n"
        " {\"level\": \"WARN\", \"path\": \"plan.zones\", \"message\": \"small\", \"hint\": \"\"}\n]\n");
    CHECK(val.read && val.errors.size() == 1 && val.warnings.size() == 1, "validator output read");
    CHECK(A::issueText(val.errors[0]) == "ERROR plan.biome: unknown biome Fix: use one of cave", "issue text");
    CHECK(A::readValidation("[]").read && A::readValidation("[]").errors.empty(), "a clean plan");
    CHECK(!A::readValidation("Traceback (most recent call last)").read, "a crash is not read as clean");

    // ------------------------------------------------------------------ A3: sign and book
    A::LoreInput li;
    li.titleEn = "The Drowned Vigil";
    li.titlePt = "A Vigília Afogada";
    li.tone = "sea";
    li.steps = {"kill: Ghoul (12)", "reach: the sunken altar"};
    li.monsters = {"Ghoul"};
    li.english = true;
    const A::Request rl = A::loreRequest(li);
    CHECK(has(rl.system, "sign_pt") && has(rl.system, "sign_en") && has(rl.user, "A Vigília Afogada") && has(rl.user, "- kill: Ghoul (12)"),
          "lore request");
    li.english = false;
    CHECK(!has(A::loreRequest(li).system, "sign_en"), "pt only when English is not wanted");
    std::string longBook;
    for (int i = 0; i < 200; ++i) longBook += "águas ";
    const std::string lore = "{\"sign_pt\": \"Aqui jazem os afogados.\\r\\n\\n\\n\\nCuidado.\", \"book_pt\": \"" + longBook +
                             "\", \"sign_en\": \"Here lie the drowned.\", \"book_en\": \"The vigil\\tnever ends.\"}";
    A::Lore l = A::readLore(lore, true);
    CHECK(l.ok && l.signPt == "Aqui jazem os afogados.\n\nCuidado." && l.bookEn == "The vigil never ends.", "texts made plain");
    CHECK(l.bookPt.size() <= A::kBookBytes && l.bookPt.size() > A::kBookBytes / 2 && l.notes.size() == 1, "book cut");
    CHECK((static_cast<unsigned char>(l.bookPt.back()) & 0xC0) != 0x80 || l.bookPt.back() == 's', "cut on a character");
    l = A::readLore("{\"sign_pt\": \"Veja <b>isto</b>\", \"book_pt\": \"https://example.invalid\"}", false);
    CHECK(!l.ok && l.refusals.size() == 2, "markup and links refused");
    l = A::readLore("{\"sign_pt\": \"Placa\", \"book_pt\": \"Livro\"}", true);
    CHECK(!l.ok && l.refusals.size() == 2, "English asked and missing");
    l = A::readLore("{\"sign_pt\": \"Placa\", \"book_pt\": \"Livro\"}", false);
    CHECK(l.ok && l.signEn.empty(), "pt only");
    CHECK(!A::readLore("no json", false).ok, "no JSON");
    CHECK(A::loreText("Sign", "Placa", "both", 255) == "Sign\n\nPlaca" && A::loreText("", "Placa", "en", 255) == "Placa" &&
              A::loreText("Sign", "Placa", "pt", 255) == "Placa",
          "the language mix");
    CHECK(A::loreText(std::string(200, 'a'), std::string(200, 'b'), "both", 255).size() <= 255, "the mix fits the item");
    CHECK(A::cutText("abc def", 5) == "abc" && A::cutText("ação", 2) == "a", "cut at a space, never inside a character");

    // ------------------------------------------------------------------ A4: region names
    std::vector<A::Region> regions(2);
    regions[0].id = 3;
    regions[0].kind = "hunt";
    regions[0].width = 50;
    regions[0].height = 40;
    regions[0].levelLo = 100;
    regions[0].levelHi = 150;
    regions[0].monsters = {{"Ghoul", 14}};
    regions[0].grounds = {{"swamp grass", 900}};
    regions[1].id = 7;
    regions[1].kind = "cave";
    regions[1].name = "zone 7";
    const A::Request rr = A::regionsRequest(regions, v);
    CHECK(has(rr.user, "id 3, hunt, 50 x 40 tiles") && has(rr.user, "Ghoul 14") && has(rr.user, "named now \"zone 7\""), "regions request");
    CHECK(!has(rr.user, "\"x\"") && has(rr.system, "\"regions\""), "sizes, no positions");
    const std::string names =
        "{\"regions\": [{\"id\": 3, \"name_en\": \"Ghoul Mire\", \"name_pt\": \"Brejo dos Carniçais\", \"prompt\": \"swamp with river, level 120, eerie\"},"
        " {\"id\": 3, \"name_en\": \"Again\", \"name_pt\": \"De novo\", \"prompt\": \"cave\"},"
        " {\"id\": 9, \"name_en\": \"Not asked\", \"name_pt\": \"Não pedida\", \"prompt\": \"cave\"},"
        " {\"id\": 7, \"name_en\": \"Cave 7\", \"name_pt\": \"Caverna\", \"prompt\": \"cave\"}]}";
    A::RegionNames rn = A::readRegions(names, regions, v);
    CHECK(rn.ok && rn.names.size() == 1 && rn.names[0].id == 3 && rn.names[0].pt == "Brejo dos Carniçais", "one usable name");
    CHECK(rn.names[0].prompt == "swamp with river, level 120" && rn.names[0].dropped == std::vector<std::string>({"eerie"}), "prompt held to the table");
    CHECK(rn.missing == std::vector<int>({7}) && rn.refusals.size() == 2, "not asked and a digit refused, 7 missing");
    CHECK(!A::readRegions("{}", regions, v).ok, "no list");
    CHECK(A::nameOk("Brejo d'Água") && !A::nameOk("A") && !A::nameOk("Zone <b>") && !A::nameOk(std::string(41, 'a')) && !A::nameOk("- -"), "name rule");
    std::vector<A::Region> lots(60);
    for (int i = 0; i < 60; ++i) lots[static_cast<size_t>(i)].id = i;
    const A::Request rlots = A::regionsRequest(lots, v);
    CHECK(has(rlots.user, "- id 39,") && !has(rlots.user, "- id 40,"), "at most 40 regions");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("AI helpers core: ok (%zu words in the table, the request is %zu bytes)\n", v.words.size(), body.size());
    return 0;
}
