-- Marriage (O935): numbers of data/lib/chaos_marriage.lua and marriage.lua (server/README.md "Marriage (O935)").
-- The wedding itself keeps the base priest's flow (script Lynda.lua, NPC Melys): a wedding ring and a wedding outfit box
-- from each of the two, both online when the second one accepts, the engraved rings at the celebration.
return {
	table = "chaos_marriage", -- one row per character (server/sql/chaos_marriage.sql; also created at startup)
	divorceFee = 10000, -- gold for a divorce at the priest (carried coins, then the bank); 0 = free
	weddingRing = 2121, -- ITEM_WEDDING_RING of the base script (defined only when nothing defines it)
	engravedRing = 10502, -- ITEM_ENGRAVED_WEDDING_RING of the base script
	loginNotice = true, -- tell both spouses when one of them logs in while the other is online
}
