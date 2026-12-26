// Test of src/chaostxn.h (server src-patch 0117): which statements of a transaction may still run after its connection was lost.
// The header is cut out of the patch: server/tools/lost_transaction_patch_test.py runs it.
#include "chaostxn.h"

#include <iostream>

static int bad = 0;
static void want(bool ok, const char* what)
{
	if (!ok) {
		++bad;
		std::cout << "FAIL " << what << "\n";
	}
}

int main()
{
	using namespace ChaosTxn;
	want(headOf("BEGIN") == Head::Begin && headOf("  start\n transaction") == Head::Begin, "a transaction starts");
	want(headOf("commit") == Head::Commit && headOf("ROLLBACK;") == Head::Rollback, "a transaction ends");
	want(headOf("START SLAVE") == Head::Other && headOf("BEGINNING") == Head::Other && headOf("") == Head::Other &&
	     headOf("INSERT INTO `t` VALUES ('COMMIT')") == Head::Other, "anything else");

	Guard g;
	want(g.allows(Head::Other) && !g.broke(Head::Other) && !g.isLost(), "outside a transaction a statement is repeated");
	want(!g.broke(Head::Begin), "a BEGIN is repeated");
	g.done(Head::Begin);
	g.done(Head::Other);
	want(g.allows(Head::Other) && g.broke(Head::Other) && g.isLost(), "inside a transaction it is not");
	want(!g.allows(Head::Other) && !g.allows(Head::Other), "nothing after the loss runs");
	want(!g.allows(Head::Commit), "the COMMIT fails");
	want(g.allows(Head::Other) && g.allows(Head::Commit), "and the lost transaction is over");

	g.done(Head::Begin);
	g.broke(Head::Other);
	want(g.allows(Head::Rollback) && !g.broke(Head::Rollback), "a ROLLBACK runs, and is repeated");
	g.done(Head::Rollback);
	want(g.allows(Head::Other) && !g.isLost(), "the lost transaction is over after it");

	g.done(Head::Begin);
	g.broke(Head::Other);
	want(g.allows(Head::Begin), "a new transaction starts after a lost one");
	g.done(Head::Begin);
	want(g.allows(Head::Other) && !g.isLost(), "and its statements run");
	want(g.broke(Head::Commit) && !g.isLost() && g.allows(Head::Other), "the connection lost at the COMMIT: it fails and is over");
	if (!bad) {
		std::cout << "chaostxn_test: OK\n";
	}
	return bad ? 1 : 0;
}
