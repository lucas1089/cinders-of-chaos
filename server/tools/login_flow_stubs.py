"""The game login of the engine (ProtocolGame::login, connect, release and the client guard of src/protocolgame.cpp) in a
small C++ program, for guard_takeover_patch_test.py and login_closed_patch_test.py. The functions are the real text of the
source; everything they call is a stub with a clock of its own. A Net is the other end of one connection: what the server
sent, and a client that answers the check of the guard 100 ms after it came."""
import engine_patch_check as epc

FUNCTIONS = ('void ProtocolGame::release()', 'bool ProtocolGame::clientGuardLogin(', 'void ProtocolGame::clientGuardChallenge()',
             'void ProtocolGame::clientGuardTimeout()', 'bool ProtocolGame::clientGuardFail(',
             'void ProtocolGame::onExtendedOpcode(', 'void ProtocolGame::login(', 'void ProtocolGame::connect(')

STUBS = r'''
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <ctime>
#include <functional>
#include <list>
#include <map>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace fmt { template <typename... A> std::string format(const char* f, A&&...) { return f; } }
enum OperatingSystem_t { CLIENTOS_OTCLIENT_LINUX = 10, CLIENTOS_OTCLIENT_WINDOWS = 11 };
enum { ACCOUNT_TYPE_NORMAL = 1, ACCOUNT_TYPE_GAMEMASTER = 5 };
enum { PlayerFlag_CanAlwaysLogin, PlayerFlag_CannotBeBanned };
enum { GAME_STATE_NORMAL, GAME_STATE_CLOSING, GAME_STATE_CLOSED };
enum class GuardState : uint8_t { None, Pending, Verified, Logged, Failed, Bypass };
struct ConfigManager {
	enum { ALLOW_CLONES, ONE_PLAYER_ON_ACCOUNT, REPLACE_KICK_ON_LOGIN };
	bool getBoolean(int key) const { return key == REPLACE_KICK_ON_LOGIN; }
} g_config;

// the scheduler: tasks by time, run(ms) moves the clock
struct Task { int64_t delay; std::function<void()> run; };
template <typename F> Task* createSchedulerTask(int64_t delay, F f) { return new Task{delay, f}; }
struct Scheduler {
	int64_t now = 0;
	uint32_t last = 0;
	std::map<std::pair<int64_t, uint32_t>, std::function<void()>> tasks;
	uint32_t addEvent(Task* t) { std::unique_ptr<Task> own(t); tasks[{now + t->delay, ++last}] = t->run; return last; }
	void stopEvent(uint32_t id) {
		for (auto it = tasks.begin(); it != tasks.end(); ++it) { if (it->first.second == id) { tasks.erase(it); return; } }
	}
	void run(int64_t ms) {
		const int64_t end = now + ms;
		while (!tasks.empty() && tasks.begin()->first.first <= end) {
			auto task = tasks.begin()->second;
			now = tasks.begin()->first.first;
			tasks.erase(tasks.begin());
			task();
		}
		now = end;
	}
} g_scheduler;

struct NetworkMessage {
	std::vector<uint8_t> bytes;
	std::string text;
	void addByte(uint8_t b) { bytes.push_back(b); }
	void addString(const std::string& s) { text += s; }
	template <typename T> void add(T) {}
};
using OutputMessage = NetworkMessage;
struct Connection { void endPreAuth() {} };
struct Position {};
struct BanInfo { std::string reason, bannedBy; time_t expiresAt = 0; };
struct IOBan { static bool isAccountBanned(uint32_t, BanInfo&) { return false; } static bool isPlayerNamelocked(uint32_t) { return false; } };
static std::string formatDateShort(time_t) { return ""; }

struct Protocol {
	virtual ~Protocol() = default;
	virtual void release() {}
};
class ProtocolGame;
struct Player {
	Player(std::shared_ptr<ProtocolGame> p) : client(std::move(p)) {}
	std::shared_ptr<ProtocolGame> client;
	std::string name;
	uint32_t id = 0, lastIP = 0;
	time_t lastLoginSaved = 0, onlineCountedAt = 0;
	bool isConnecting = false, removed = false;
	void setName(const std::string& n) { name = n; }
	const std::string& getName() const { return name; }
	void incrementReferenceCounter() {}
	void decrementReferenceCounter() {}
	void setID() { static uint32_t last = 0; id = ++last; }
	uint32_t getID() const { return id; }
	uint32_t getGUID() const { return id; }
	uint32_t getAccount() const { return 1; }
	int getAccountType() const { return ACCOUNT_TYPE_NORMAL; }
	bool hasFlag(int) const { return false; }
	void setOperatingSystem(OperatingSystem_t) {}
	Position getLoginPosition() const { return {}; }
	Position getTemplePosition() const { return {}; }
	Position getPosition() const { return {}; }
	bool registerCreatureEvent(const std::string&) { return true; }
	uint32_t getIP() const { return 1; }
	bool isRemoved() const { return removed; }
	void clearModalWindows() {}
	void receivePing() {}
	void resetIdleTime() {}
	void disconnect();
	void kickPlayer(bool) { disconnect(); removed = true; }
};
struct Game {
	std::vector<Player*> players;
	std::vector<uint8_t> opcodes; // extended opcodes that reached the game
	Player* find(std::function<bool(Player*)> is) { for (Player* p : players) { if (!p->removed && is(p)) { return p; } } return nullptr; }
	Player* getPlayerByName(const std::string& n) { return find([&](Player* p) { return p->name == n; }); }
	Player* getPlayerByID(uint32_t id) { return find([&](Player* p) { return p->id == id; }); }
	Player* getPlayerByAccount(uint32_t) { return nullptr; }
	int getGameState() const { return GAME_STATE_NORMAL; }
	bool placeCreature(Player* p, const Position&, bool = false, bool = false) { players.push_back(p); return true; }
	void parsePlayerExtendedOpcode(uint32_t, uint8_t opcode, const std::string&) { opcodes.push_back(opcode); }
} g_game;
struct Chat { void removeUserFromAllChannels(const Player&) {} } chatStub, *g_chat = &chatStub;
struct IOLoginData {
	static bool preloadPlayer(Player*, const std::string&) { return true; }
	static bool loadPlayerById(Player*, uint32_t) { return true; }
	static int getAccountType(uint32_t) { return ACCOUNT_TYPE_NORMAL; }
	static bool isChaosTester(uint32_t) { return false; }
};
struct ChaosCastServer { static ChaosCastServer& get() { static ChaosCastServer s; return s; } void targetGone(uint32_t) {} };
static std::size_t clientLogin(const Player&) { return 0; }
static uint8_t getWaitTime(std::size_t) { return 5; }
static std::vector<int> priorityWaitList, waitList;

namespace ClientGuard {
enum class Mode : uint8_t { Off, Log, Enforce };
enum class Answer : uint8_t { Ok, Wrong };
constexpr uint8_t HANDSHAKE_OPCODE = 189;
constexpr size_t QUEUE_LIMIT = 64;
static Mode mode() { return Mode::Enforce; }
static bool isStaffIp(uint32_t) { return false; }
static std::string gateReason(uint32_t id) { return id ? "" : "not the official client"; }
static std::string refusalMessage() { return "Please use the official client"; }
static uint32_t timeoutSeconds() { return 10; }
static std::string makeNonce() { static int n = 0; return "nonce" + std::to_string(++n); }
static std::string challengePayload(const std::string& nonce) { return "cg1:" + nonce; }
static const char* answerText(Answer) { return "wrong answer"; }
static uint16_t buildOf(uint32_t id) { return static_cast<uint16_t>(id); }
static Answer checkAnswer(const std::string& a, const std::string& nonce, const std::string&, const std::string&, uint16_t) {
	return a == "cg1:" + nonce ? Answer::Ok : Answer::Wrong;
}
static void log(const std::string&, uint32_t, const std::string&, const std::string&, uint32_t, const std::string&) {}
}

// the other end of one connection
struct Net {
	bool closed = false, answers = true;
	int challenges = 0;
	int64_t challengedAt = -1;
	std::string refused;              // the last refusal (0x14)
	std::shared_ptr<Connection> connection = std::make_shared<Connection>();
};
class ProtocolGame final : public Protocol, public std::enable_shared_from_this<ProtocolGame> {
	public:
		Net net;
		Player* player = nullptr;
		bool acceptPackets = false, released = false, guardQueueFull = false;
		uint16_t otclientV8 = 0;
		uint32_t eventConnect = 0, guardEvent = 0, guardClientId = 175;
		GuardState guardState = GuardState::None;
		std::string guardAccount = "acc", guardCharacter = "Ana", guardNonce;
		std::vector<std::pair<uint8_t, std::string>> guardQueue;

		void release() override;
		void login(const std::string& name, uint32_t accountId, OperatingSystem_t operatingSystem);
		void connect(uint32_t playerId, OperatingSystem_t operatingSystem);
		bool clientGuardLogin(uint32_t accountId, OperatingSystem_t operatingSystem);
		void clientGuardChallenge();
		void clientGuardTimeout();
		bool clientGuardFail(const std::string& reason);
		void onExtendedOpcode(uint8_t opcode, const std::string& buffer);

		std::shared_ptr<ProtocolGame> getThis() { return shared_from_this(); }
		std::shared_ptr<Connection> getConnection() const { return net.connection; }
		bool isConnectionExpired() const { return !net.connection; }
		uint32_t getIP() const { return 1; }
		// what parsePacket() does with an extended opcode
		void receive(uint8_t opcode, const std::string& text) { if (acceptPackets && !net.closed) { onExtendedOpcode(opcode, text); } }
		void writeToOutputBuffer(const NetworkMessage& m) {
			if (m.bytes.size() > 1 && m.bytes[0] == 0x32 && m.bytes[1] == ClientGuard::HANDSHAKE_OPCODE) {
				++net.challenges;
				net.challengedAt = g_scheduler.now;
				if (net.answers) {
					auto self = getThis();
					g_scheduler.addEvent(createSchedulerTask(100, [self, m]() { self->receive(ClientGuard::HANDSHAKE_OPCODE, m.text); }));
				}
			}
		}
		void send(const std::shared_ptr<OutputMessage>& m) { if (!m->bytes.empty() && m->bytes[0] == 0x14) { net.refused = m->text; } }
		void disconnectClient(const std::string& why) { net.refused = why; disconnect(); }
		// Connection::close(): release() is queued for the dispatcher; the object goes once its last packet is out
		void disconnect() { close(true); }
		void close(bool gone) {
			if (!net.closed) {
				net.closed = true;
				auto self = getThis();
				g_scheduler.addEvent(createSchedulerTask(0, [self]() { self->release(); }));
			}
			if (gone) { net.connection.reset(); }
		}
		void sendFeatures() {}
		void sendAddCreature(Player*, const Position&, int, bool) {}
};
void Player::disconnect() { if (client) { client->disconnect(); } }
struct OutputMessagePool {
	std::list<std::shared_ptr<Protocol>> autosend;
	static OutputMessagePool& getInstance() { static OutputMessagePool p; return p; }
	static std::shared_ptr<OutputMessage> getOutputMessage() { return std::make_shared<OutputMessage>(); }
	void addProtocolToAutosend(std::shared_ptr<Protocol> p) { autosend.push_back(std::move(p)); }
	void removeProtocolFromAutosend(const std::shared_ptr<Protocol>& p) { autosend.remove(p); }
};
'''

CASES = r'''
static int bad = 0;
static void want(bool ok, const char* what) { if (!ok) { bad = 1; std::printf("FAIL %s\n", what); } }
// a new game: nobody online
static void fresh() { g_scheduler.tasks.clear(); g_game.players.clear(); g_game.opcodes.clear(); OutputMessagePool::getInstance().autosend.clear(); }
static std::shared_ptr<ProtocolGame> client() { return std::make_shared<ProtocolGame>(); }
static void login(const std::shared_ptr<ProtocolGame>& p) { p->login("Ana", 1, CLIENTOS_OTCLIENT_WINDOWS); }
static bool playing(const std::shared_ptr<ProtocolGame>& p) { return p->player && !p->player->removed && p->player->client == p && !p->net.closed; }
'''


def program(source, cases):
    """the C++ text: the stubs, the real functions of source (src/protocolgame.cpp), then `cases` in main()"""
    code = ''.join(epc.function(source, f) for f in FUNCTIONS)
    return STUBS + code + CASES + 'int main()\n{\n' + cases + '\treturn bad;\n}\n'
