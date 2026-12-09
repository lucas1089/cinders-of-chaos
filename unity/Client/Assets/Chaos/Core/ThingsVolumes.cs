// The main client's sprite pair volumes beside chaos.pack (O901, base patch 0240, client/BASE.md "Client packs"). A pack built
// with pack_client.py build --split-things holds no data/things/: it names the volumes chaos_things_01.pack, _02, ... (plain
// store-only ZIPs beside it, each under 2 GiB) and their sizes in chaos_things.txt, under its GCM tag. The engine checks each
// volume against its listed size and mounts it from disk behind the pack; this reader does the same for the Unity client's
// chaos.pack fallback (ThingsPair.cs): the list parsed by the rules of chaosthings::parseList, every volume a file of exactly
// the listed size, its central directory read and each member's data located through its local header. A member is then read
// in place (SubStream over the volume file), so the sprite shards stay on disk as they do in the engine; only the dat and the
// shard index are read whole.
//
// With encrypt_pair (O827) the volume members are pair files (CHPR) for the key the login server sends: this reader finds them
// but the pair cannot be read without that key (ThingsPair.cs says so); the Unity client's own things_enc/ blobs come first.
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace Chaos.Core
{
    public static class ThingsVolumes
    {
        public const string ListName = "chaos_things.txt", Header = "chaos-things 1";
        public const int MaxVolumes = 99;
        public const long MaxVolumeSize = 1L << 31;       // chaosthings.h kMaxVolumeSize: a listed size must be below it

        public sealed class Volume
        {
            public string Name;
            public long Size;
        }

        /// <summary>Where a member's bytes lie: the volume file, the offset of its data and its length (stored, so as many bytes).</summary>
        public sealed class Member
        {
            public string Path, Volume;
            public long Offset, Size;
        }

        /// <summary>chaos_things_NN.pack, NN the 1-based place, two digits (chaosthings::volumeName).</summary>
        public static string VolumeName(int index) => "chaos_things_" + (char)('0' + index / 10 % 10) + (char)('0' + index % 10) + ".pack";

        /// <summary>The list, by the rules of chaosthings::parseList (base patch 0240) and pack_client.py parse_things_list: the header,
        /// then "name size" per volume, names in order from 01, sizes 1 .. 2 GiB - 1 in plain decimal, at least one volume, at most 99;
        /// a '\r' before a '\n' and one final newline allowed. ProtocolException says what is wrong.</summary>
        public static List<Volume> ParseList(string text)
        {
            var lines = new List<string>();
            int start = 0;
            text = text ?? "";
            while (start < text.Length)
            {
                int end = text.IndexOf('\n', start);
                if (end < 0) end = text.Length;
                string line = text.Substring(start, end - start);
                if (line.EndsWith("\r", StringComparison.Ordinal)) line = line.Substring(0, line.Length - 1);
                lines.Add(line);
                start = end + 1;
            }
            if (lines.Count == 0 || lines[0] != Header) throw new ProtocolException("sprite pair volumes: no '" + Header + "' header");
            if (lines.Count < 2) throw new ProtocolException("sprite pair volumes: no volume");
            if (lines.Count - 1 > MaxVolumes) throw new ProtocolException("sprite pair volumes: too many volumes");
            var vols = new List<Volume>();
            for (int i = 1; i < lines.Count; i++)
            {
                string line = lines[i];
                int sp = line.IndexOf(' ');
                if (sp < 0 || line.IndexOf(' ', sp + 1) >= 0) throw new ProtocolException("sprite pair volumes: line " + (i + 1) + ": not 'name size'");
                string name = line.Substring(0, sp), num = line.Substring(sp + 1);
                if (name != VolumeName(i)) throw new ProtocolException("sprite pair volumes: line " + (i + 1) + ": expected " + VolumeName(i));
                if (num.Length == 0 || num.Length > 10 || num[0] == '0') throw new ProtocolException("sprite pair volumes: line " + (i + 1) + ": bad size");
                long size = 0;
                foreach (char c in num)
                {
                    if (c < '0' || c > '9') throw new ProtocolException("sprite pair volumes: line " + (i + 1) + ": bad size");
                    size = size * 10 + (c - '0');
                }
                if (size >= MaxVolumeSize) throw new ProtocolException("sprite pair volumes: line " + (i + 1) + ": volume of 2 GiB or more");
                vols.Add(new Volume { Name = name, Size = size });
            }
            return vols;
        }

        /// <summary>Checks every listed volume in `dir` (a file of exactly the listed size, as the engine does before it mounts it) and
        /// returns the members `want` accepts, by name; a name in two volumes is taken from the first, as PhysFS finds it in the
        /// first mounted. ProtocolException for a missing or cut volume or a ZIP the engine's packer would not write.</summary>
        public static Dictionary<string, Member> Open(IPairFiles fs, string dir, string listText, Func<string, bool> want)
        {
            var result = new Dictionary<string, Member>(StringComparer.Ordinal);
            foreach (var v in ParseList(listText))
            {
                string path = string.IsNullOrEmpty(dir) ? v.Name : System.IO.Path.Combine(dir, v.Name);
                if (!fs.Exists(path) || fs.Length(path) != v.Size)
                    throw new ProtocolException("the sprite pair volume " + v.Name + " is missing or not the one of this chaos.pack (" + v.Size + " bytes expected); install the game again from the launcher");
                Dictionary<string, Member> members;
                using (var s = fs.Open(path)) members = ReadDirectory(s, v.Size, v.Name);
                foreach (var kv in members)
                {
                    if (want != null && !want(kv.Key)) continue;
                    if (result.ContainsKey(kv.Key)) continue;
                    kv.Value.Path = path;
                    result[kv.Key] = kv.Value;
                }
            }
            return result;
        }

        /// <summary>The members of one store-only ZIP volume: the end record (no comment past 64 KB, one disk), the central directory,
        /// each local header (signature, name, then the data right after its extra field). Folders are left out. Refused: a member
        /// that is not stored, encrypted, of a Zip64 size or offset, an unsafe name, one name twice, data past the directory.</summary>
        public static Dictionary<string, Member> ReadDirectory(Stream s, long length, string volume)
        {
            if (length < 22) throw new ProtocolException(volume + ": not a ZIP");
            int tail = (int)Math.Min(length, 22 + 65535);
            var buf = new byte[tail];
            s.Seek(length - tail, SeekOrigin.Begin);
            ReadExactly(s, buf, tail, volume);
            int e = -1;
            for (int i = tail - 22; i >= 0; i--)
                if (Le32(buf, i) == 0x06054b50 && i + 22 + Le16(buf, i + 20) == tail) { e = i; break; }
            if (e < 0) throw new ProtocolException(volume + ": not a ZIP (no end record)");
            int count = Le16(buf, e + 10);
            uint cdSize = Le32(buf, e + 12), cdStart = Le32(buf, e + 16);
            long eocdAt = length - tail + e;
            if (Le16(buf, e + 4) != 0 || Le16(buf, e + 6) != 0 || Le16(buf, e + 8) != count || cdStart == 0xFFFFFFFFu || cdStart + (long)cdSize != eocdAt)
                throw new ProtocolException(volume + ": a ZIP the client's packer does not write (several disks, Zip64 or a gap before the end record)");
            var cd = new byte[cdSize];
            s.Seek(cdStart, SeekOrigin.Begin);
            ReadExactly(s, cd, cd.Length, volume);
            var map = new Dictionary<string, Member>(StringComparer.Ordinal);
            int p = 0;
            var local = new byte[30];
            for (int i = 0; i < count; i++)
            {
                if (p + 46 > cd.Length || Le32(cd, p) != 0x02014b50) throw new ProtocolException(volume + ": broken central directory");
                int flags = Le16(cd, p + 8), method = Le16(cd, p + 10);
                uint csize = Le32(cd, p + 20), usize = Le32(cd, p + 24), off = Le32(cd, p + 42);
                int nlen = Le16(cd, p + 28), elen = Le16(cd, p + 30), clen = Le16(cd, p + 32);
                if (p + 46 + nlen > cd.Length) throw new ProtocolException(volume + ": broken central directory");
                string name = Encoding.UTF8.GetString(cd, p + 46, nlen);
                p += 46 + nlen + elen + clen;
                if (method != 0 || (flags & 1) != 0 || csize != usize || usize == 0xFFFFFFFFu || off == 0xFFFFFFFFu)
                    throw new ProtocolException(volume + ": member " + name + " is not stored (the client's packer stores every member)");
                if (!PackReader.SafeName(name)) throw new ProtocolException(volume + ": unsafe member name");
                if (name.EndsWith("/", StringComparison.Ordinal)) continue;
                if (off + 30L > cdStart) throw new ProtocolException(volume + ": member " + name + " starts past the directory");
                s.Seek(off, SeekOrigin.Begin);
                ReadExactly(s, local, 30, volume);
                int lnlen = Le16(local, 26), lelen = Le16(local, 28);
                if (Le32(local, 0) != 0x04034b50 || lnlen != nlen || Le16(local, 8) != 0) throw new ProtocolException(volume + ": member " + name + " has a broken local header");
                var lname = new byte[lnlen];
                ReadExactly(s, lname, lnlen, volume);
                if (Encoding.UTF8.GetString(lname) != name) throw new ProtocolException(volume + ": member " + name + " has another name in its local header");
                long data = off + 30L + lnlen + lelen;
                if (data + usize > cdStart) throw new ProtocolException(volume + ": member " + name + " runs past the directory");
                if (map.ContainsKey(name)) throw new ProtocolException(volume + ": member " + name + " twice");
                map[name] = new Member { Volume = volume, Offset = data, Size = usize };
            }
            if (p != cd.Length) throw new ProtocolException(volume + ": broken central directory");
            return map;
        }

        /// <summary>A member's bytes, whole (the dat, the shard index).</summary>
        public static byte[] ReadMember(IPairFiles fs, Member m)
        {
            if (m.Size > int.MaxValue - 64) throw new ProtocolException(m.Volume + ": member too large to read whole");
            var b = new byte[m.Size];
            using (var s = fs.Open(m.Path))
            {
                s.Seek(m.Offset, SeekOrigin.Begin);
                ReadExactly(s, b, b.Length, m.Volume);
            }
            return b;
        }

        /// <summary>A member read in place: a seekable window of the volume file (the sprite shards, read record by record).</summary>
        public static Stream OpenMember(IPairFiles fs, Member m) => new SubStream(fs.Open(m.Path), m.Offset, m.Size);

        static void ReadExactly(Stream s, byte[] b, int n, string volume)
        {
            int got = 0;
            while (got < n)
            {
                int k = s.Read(b, got, n - got);
                if (k <= 0) throw new ProtocolException(volume + ": short read");
                got += k;
            }
        }

        static int Le16(byte[] b, int i) => b[i] | b[i + 1] << 8;
        static uint Le32(byte[] b, int i) => (uint)(b[i] | b[i + 1] << 8 | b[i + 2] << 16 | b[i + 3] << 24);
    }

    /// <summary>A read-only, seekable window [offset, offset + length) of another stream, which it owns.</summary>
    public sealed class SubStream : Stream
    {
        readonly Stream inner;
        readonly long offset, length;
        long pos;

        public SubStream(Stream inner, long offset, long length)
        {
            if (inner == null || !inner.CanSeek) throw new ArgumentException("a seekable stream is needed");
            if (offset < 0 || length < 0 || offset + length > inner.Length) { inner.Dispose(); throw new ProtocolException("member outside its volume"); }
            this.inner = inner; this.offset = offset; this.length = length;
        }

        public override int Read(byte[] b, int off, int count)
        {
            if (pos >= length || count <= 0) return 0;
            int k = (int)Math.Min(count, length - pos);
            inner.Seek(offset + pos, SeekOrigin.Begin);
            int n = inner.Read(b, off, k);
            if (n > 0) pos += n;
            return n;
        }

        public override long Seek(long o, SeekOrigin so)
        {
            long to = so == SeekOrigin.Begin ? o : so == SeekOrigin.Current ? pos + o : length + o;
            if (to < 0) throw new IOException("seek before the start of the member");
            pos = to;
            return pos;
        }

        public override bool CanRead => true;
        public override bool CanSeek => true;
        public override bool CanWrite => false;
        public override long Length => length;
        public override long Position { get => pos; set => Seek(value, SeekOrigin.Begin); }
        public override void Flush() { }
        public override void SetLength(long v) => throw new NotSupportedException();
        public override void Write(byte[] b, int o, int c) => throw new NotSupportedException();
        protected override void Dispose(bool disposing) { if (disposing) inner.Dispose(); base.Dispose(disposing); }
    }
}
