#!/usr/bin/env python3
"""TEST ONLY: what stands between a player and the WebSocket bridge when the game runs through Cloudflare (O826, O1136).

  tunnel_edge.py --listen 127.0.0.1:8443 --to 127.0.0.1:8099 --cert CERT --key KEY --ip 203.0.113.7 [--delay-ms N]

It ends the TLS of the client, as the edge does, takes every CF- header the client sent out of the request, adds
CF-Connecting-IP with the address of --ip and CF-Ray, and passes the bytes on to the bridge, as cloudflared does. A bridge
that does not answer is a 502. --delay-ms holds each piece back that long, each way. SIGUSR1 cuts every open connection.
One line per request on the standard output: `edge: PATH STATUS`. It listens on a loopback address only.
"""
import argparse
import asyncio
import re
import signal
import ssl
import sys

HEAD_LIMIT = 8192
PIECE = 65536


def address(text):
    m = re.fullmatch(r'(127\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d{1,5})', text)
    if not m or not 0 <= int(m.group(2)) <= 65535:
        raise argparse.ArgumentTypeError('a loopback ADDRESS:PORT, not %r' % text)
    return m.group(1), int(m.group(2))


def rewrite(head, ip):
    """the request head for the bridge: no CF- header of the client, ours at the end; ValueError when it is no request"""
    lines = head.decode('latin-1').split('\r\n')
    if not re.fullmatch(r'GET /\S* HTTP/1\.1', lines[0]) or lines[-2:] != ['', '']:
        raise ValueError('not a GET request')
    keep = [line for line in lines[1:-2] if not line.lower().startswith('cf-')]
    return '\r\n'.join([lines[0]] + keep + ['CF-Connecting-IP: ' + ip, 'CF-Ray: 0000000000000000-TST', '', '']).encode('latin-1')


class Edge:
    def __init__(self, to, ip, delay=0.0):
        self.to, self.ip, self.delay, self.open = to, ip, delay, set()

    def cut(self):
        """the connections open now end at once, without a WebSocket close"""
        n = len(self.open)
        for w in list(self.open):
            w.transport.abort()
        print('edge: cut %d' % n, flush=True)

    async def pipe(self, reader, writer):
        """bytes in order, each piece --delay-ms after it came; a full writer slows the reader down"""
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue(64)

        async def read():
            while True:
                data = await reader.read(PIECE)
                await queue.put((loop.time() + self.delay, data))
                if not data:
                    return

        task = asyncio.create_task(read())
        try:
            while True:
                at, data = await queue.get()
                if not data:
                    return
                if at > loop.time():
                    await asyncio.sleep(at - loop.time())
                writer.write(data)
                await writer.drain()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def serve(self, reader, writer):
        up = None
        self.open.add(writer)
        try:
            head = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 10)
            path = head.split(b' ')[1].decode('latin-1') if head.count(b' ') > 1 else '?'
            try:
                new = rewrite(head, self.ip)
            except ValueError:
                writer.write(b'HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
                return await writer.drain()
            try:
                up_reader, up = await asyncio.wait_for(asyncio.open_connection(*self.to), 5)
                up.write(new)
                first = await asyncio.wait_for(up_reader.readuntil(b'\r\n\r\n'), 10)
            except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError):
                print('edge: %s 502' % path, flush=True)
                writer.write(b'HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
                return await writer.drain()
            print('edge: %s %s' % (path, first.split(b' ')[1].decode('latin-1')), flush=True)
            writer.write(first)
            await writer.drain()
            ways = [asyncio.create_task(self.pipe(reader, up)), asyncio.create_task(self.pipe(up_reader, writer))]
            await asyncio.wait(ways, return_when=asyncio.FIRST_COMPLETED)
            for w in ways:
                w.cancel()
            await asyncio.gather(*ways, return_exceptions=True)
        except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            pass
        finally:
            self.open.discard(writer)
            for w in (writer, up):
                if w is not None:
                    w.close()


async def run(args):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(args.cert, args.key)
    edge = Edge(args.to, args.ip, args.delay_ms / 1000)
    server = await asyncio.start_server(edge.serve, *args.listen, ssl=ctx, limit=HEAD_LIMIT)
    asyncio.get_running_loop().add_signal_handler(signal.SIGUSR1, edge.cut)
    print('edge: listening on %s:%d' % server.sockets[0].getsockname()[:2], flush=True)
    async with server:
        await server.serve_forever()


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('--listen', type=address, required=True)
    p.add_argument('--to', type=address, required=True)
    p.add_argument('--cert', required=True)
    p.add_argument('--key', required=True)
    p.add_argument('--ip', required=True)
    p.add_argument('--delay-ms', type=int, default=0)
    args = p.parse_args(argv)
    if not re.fullmatch(r'\d{1,3}(\.\d{1,3}){3}', args.ip):
        p.error('--ip: an IPv4 address')
    asyncio.run(run(args))


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except KeyboardInterrupt:
        pass
