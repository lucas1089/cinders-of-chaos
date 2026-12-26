-- Forge (O1160): returns a function; after it the server's files are read from a folder first: dofile, and io.open of config.lua (the pair).
return function(over)
	if not over or over == "-" then
		return
	end
	local plain, open = dofile, io.open
	function dofile(p)
		local f = open(over .. "/" .. p, "rb")
		if f then
			f:close()
			return plain(over .. "/" .. p)
		end
		return plain(p)
	end
	io.open = function(p, mode)
		if mode == nil or mode:sub(1, 1) == "r" then
			local f = open(over .. "/" .. p, mode)
			if f then
				return f
			end
		end
		return open(p, mode)
	end
end
