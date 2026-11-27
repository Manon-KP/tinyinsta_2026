import pathlib
src = pathlib.Path(snakemake.input[0]).read_text()
start = src.index("    timeline = []\n    used_gql = False")
end = src.index("    return timeline", start)
new = (
    "    # Variante paquets30 : IN accepte au plus 30 valeurs, donc une requete par paquet de 30 auteurs\n"
    "    posts = []\n"
    "    for i in range(0, len(follows), 30):\n"
    "        q = client.query(kind='Post')\n"
    "        q.add_filter('author', 'IN', follows[i:i + 30])\n"
    "        q.order = ['-created']\n"
    "        posts.extend(q.fetch(limit=limit))\n"
    "    timeline = sorted(posts, key=lambda p: p.get('created'), reverse=True)[:limit]\n"
)
out = pathlib.Path(snakemake.output[0])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(src[:start] + new + src[end:])
