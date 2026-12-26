#!/usr/bin/env python3
"""Guard for engine src-patch 0117: a transaction that lost its connection writes nothing more.

Database::executeQuery repeated the statement after a reconnect, so the rest of a transaction ran alone, each statement
written at once: an INSERT without its DELETE doubled items, a credit without its status paid an order twice. Applies the patch
on its own context, runs the rules of src/chaostxn.h (chaostxn_test.cpp) and, with SRC_TREE=DIR (a base server folder with every
src-patch applied), the real functions of src/database.cpp on a small database that loses its connection at every statement in
turn; without the fix the same cases must fail.
Run: python3 -I server/tools/lost_transaction_patch_test.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402

CODE = r'''
#include <chrono>
#include <iostream>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#include "chaostxn.h"
enum { CR_CONNECTION_ERROR = 2002, CR_CONN_HOST_ERROR = 2003, CR_SERVER_GONE_ERROR = 2006, CR_SERVER_LOST = 2013 };
// a database: statements of an open transaction wait for the COMMIT; a lost connection drops them
struct MYSQL { std::vector<std::string> written, waiting; bool txn = false; int left = -1; unsigned int error = 0, how = CR_SERVER_LOST; };
struct MYSQL_RES {};
static MYSQL_RES someResult;
static int mysql_real_query(MYSQL* h, const char* q, size_t n)
{
	const std::string s(q, n);
	h->error = 0;
	if (h->left == 0) {
		h->left = -1; h->txn = false; h->waiting.clear(); h->error = h->how;
		return 1;
	}
	if (h->left > 0) { --h->left; }
	if (s == "BEGIN") { h->txn = true; }
	else if (s == "COMMIT" || s == "ROLLBACK") {
		if (s == "COMMIT") { h->written.insert(h->written.end(), h->waiting.begin(), h->waiting.end()); }
		h->waiting.clear(); h->txn = false;
	} else if (s.compare(0, 6, "SELECT") != 0) { (h->txn ? h->waiting : h->written).push_back(s); }
	return 0;
}
static int mysql_commit(MYSQL* h) { return mysql_real_query(h, "COMMIT", 6); }
static int mysql_rollback(MYSQL* h) { return mysql_real_query(h, "ROLLBACK", 8); }
static unsigned int mysql_errno(MYSQL* h) { return h->error; }
static const char* mysql_error(MYSQL*) { return ""; }
static MYSQL_RES* mysql_store_result(MYSQL*) { return &someResult; }
static void mysql_free_result(MYSQL_RES*) {}
struct TaskTiming { static constexpr void* current = nullptr; template <class... A> static void dbQueryDone(A&&...) {} };
struct DBResult { explicit DBResult(MYSQL_RES*) {} bool hasNext() { return true; } };
using DBResult_ptr = std::shared_ptr<DBResult>;
namespace ChaosPrefetch { struct TxnState { bool active = false; }; }
struct Database {
	static Database& getInstance() { static Database d; return d; }
	bool executeQuery(const std::string& query);
	DBResult_ptr storeQuery(const std::string& query);
	bool beginTransaction(); bool rollback(); bool commit();
	bool txnBroke(unsigned int error, ChaosTxn::Head head);
	MYSQL db; MYSQL* handle = &db;
	std::recursive_mutex databaseLock;
	ChaosPrefetch::TxnState prefetchTxn;
	ChaosTxn::Guard txnGuard;
};
namespace LoginPrefetch {
	template <class... A> void statementDone(A&&...) {}
	template <class... A> void transactionEnd(A&&...) {}
	inline bool inLogin() { return false; }
	inline bool serve(const std::string&, DBResult_ptr&) { return false; }
}
%s
static int bad = 0;
static void want(bool ok, const std::string& what) { if (!ok) { ++bad; std::cout << "FAIL " << what << "\n"; } }
// the lock is free: another thread can take it
static bool free(Database& d) { bool ok = false; std::thread([&] { ok = d.databaseLock.try_lock(); if (ok) { d.databaseLock.unlock(); } }).join(); return ok; }
int main()
{
	std::cout.setstate(std::ios::failbit); // the engine's own lines
	const std::vector<std::string> all = {"DELETE", "INSERT"};
	for (unsigned int how : {unsigned(CR_SERVER_LOST), 1213u}) {
		for (int at = -1; at < 5; ++at) {
			for (bool lua : {false, true}) {
				Database d;
				d.db.how = how; d.db.left = at;
				const std::string name = "error " + std::to_string(how) + " at statement " + std::to_string(at) + (lua ? " (db.query)" : "");
				if (how == 1213u && at == 0) { continue; } // no deadlock at a BEGIN
				bool ok = lua ? d.executeQuery("BEGIN") : d.beginTransaction();
				ok = d.executeQuery("DELETE") && ok;
				ok = (d.storeQuery("SELECT 1") != nullptr) && ok;
				ok = d.executeQuery("INSERT") && ok; // the caller does not stop at a failure
				const bool done = lua ? d.executeQuery("COMMIT") : d.commit();
				std::cout.clear();
				want(d.db.written == (done ? all : std::vector<std::string>()), name + ": all of it or nothing");
				want(done == (at < 1), name + ": the COMMIT tells which");
				want(!done || ok, name + ": no failure before a good COMMIT");
				want(free(d), name + ": the lock is given back");
				std::cout.setstate(std::ios::failbit);
				d.db.written.clear();
				want(d.executeQuery("UPDATE"), name + ": the next statement runs");
				std::cout.clear();
				want(d.db.written.size() == 1, name + ": the next statement is written");
				std::cout.setstate(std::ios::failbit);
			}
		}
	}
	Database d;
	d.db.left = 0;
	const bool alone = d.executeQuery("UPDATE");
	d.beginTransaction(); d.db.left = 0; d.executeQuery("DELETE"); d.rollback();
	const bool after = d.executeQuery("INSERT");
	std::cout.clear();
	want(alone && after && d.db.written == std::vector<std::string>({"UPDATE", "INSERT"}), "a statement of its own is repeated, also after a rollback");
	want(free(d), "the lock is given back after a rollback");
	return bad ? 1 : 0;
}
'''

t = epc.Test('0117-lost-transaction.patch', epc.testskip.given('SRC_TREE', 'the real database functions on a small database'))
t.check(sorted(t.files) == ['src/chaostxn.h', 'src/database.cpp', 'src/database.h'], 'files: %s' % sorted(t.files))
header = epc.new_file('0117-lost-transaction.patch', 'src/chaostxn.h')
with open(os.path.join(epc.HERE, 'chaostxn_test.cpp'), encoding='utf-8') as f:
    t.program('chaostxn.h', f.read(), {'chaostxn.h': header})
if t.tree:
    source = t.source('src/database.cpp')
    t.check(source.count('while (mysql_real_query(') == 2, 'two places repeat a statement')
    code = ''.join(epc.function(source, s) for s in (
        'bool Database::beginTransaction()', 'bool Database::rollback()', 'bool Database::commit()', 'bool Database::txnBroke(',
        'bool Database::executeQuery(', 'DBResult_ptr Database::storeQuery(')).replace('std::chrono::seconds(1)', 'std::chrono::milliseconds(1)')
    headers = {'chaostxn.h': t.source('src/chaostxn.h')}
    t.program('a lost connection', CODE % code, headers)
    t.program('a lost connection as before', CODE % t.undo(code, '!txnGuard.broke(head)', 'true'), headers, good=False)
sys.exit(t.done())
