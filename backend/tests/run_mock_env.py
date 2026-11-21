"""Run background mock MongoDB and FastAPI server for manual testing."""
import asyncio
import datetime
import struct
import bson
import uvicorn
from app.main import app

active_writers = set()

async def handle_mongo_wire_client(reader, writer):
    active_writers.add(writer)
    req_counter = 1000
    try:
        while True:
            header_bytes = await reader.readexactly(16)
            msg_len, req_id, resp_to, opcode = struct.unpack('<iiii', header_bytes)
            rest = await reader.readexactly(msg_len - 16)
            doc = bson.BSON(rest[5:]).decode()
            req_counter += 1
            if 'ping' in doc:
                res_doc = {'ok': 1.0}
            else:
                res_doc = {
                    'isWritablePrimary': True,
                    'maxBsonObjectSize': 16777216,
                    'maxMessageSizeBytes': 48000000,
                    'maxWriteBatchSize': 100000,
                    'localTime': datetime.datetime.now(datetime.timezone.utc),
                    'logicalSessionTimeoutMinutes': 30,
                    'minWireVersion': 0,
                    'maxWireVersion': 21,
                    'readOnly': False,
                    'ok': 1.0,
                }
            res_bson = bson.encode(res_doc)
            body = b'\x00' + res_bson
            out_header = struct.pack('<iiiiI', 20 + len(body), req_counter, req_id, 2013, 0)
            writer.write(out_header + body)
            await writer.drain()
    except Exception:
        pass
    finally:
        active_writers.discard(writer)
        try:
            writer.close()
        except Exception:
            pass

async def main():
    mongo = await asyncio.start_server(handle_mongo_wire_client, '127.0.0.1', 27017)
    cfg = uvicorn.Config(app=app, host='127.0.0.1', port=8000, log_level='info')
    srv = uvicorn.Server(cfg)
    await srv.serve()

if __name__ == '__main__':
    asyncio.run(main())
