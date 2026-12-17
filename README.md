# last-mile-agent

An independent portfolio project. It is **not affiliated with or endorsed by Zendesk**.
**Quillmont Outfitters is a fictional retailer**, and all data here is synthetic.

## Status

Milestone 1 of `SPEC.md`: synthetic data and a mock legacy order system. No agent yet.

## Run

Needs uv, make and Docker (or a compatible runtime).

```sh
make setup
make up
curl -s http://127.0.0.1:8080/oms/svc -d '<REQ><OP>ORDQ</OP><ONO>QM000001</ONO></REQ>'
make down
```

`make test` and `make lint` need no Docker.

Returns and refunds you create are kept across `make down`. To reset them, run
`docker compose down -v`.
