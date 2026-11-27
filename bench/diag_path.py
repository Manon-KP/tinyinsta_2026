import sys, time, warnings
warnings.simplefilter("ignore")
from google.cloud import datastore
client = datastore.Client(project=sys.argv[1])
print("client.gql présent :", hasattr(client, "gql"))
names = lambda n: [f"f100_u{i:05d}" for i in range(n)]
for n in (5, 10, 11, 21, 30, 31, 50, 101):
    for mode in ("gql", "query"):
        t0 = time.perf_counter()
        try:
            if mode == "gql":
                q = client.gql("SELECT * FROM Post WHERE author IN @authors ORDER BY created DESC")
                q.bindings["authors"] = names(n)
            else:
                q = client.query(kind="Post")
                q.add_filter("author", "IN", names(n))
                q.order = ["-created"]
            res = list(q.fetch(limit=20))
            print(f"{n:>3} auteurs  {mode:5} OK     {len(res)} résultats  {(time.perf_counter()-t0)*1000:.0f} ms")
        except Exception as e:
            print(f"{n:>3} auteurs  {mode:5} ERREUR {type(e).__name__}: {str(e)[:90]}")
