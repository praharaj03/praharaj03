import os, json, urllib.request, urllib.error, base64, concurrent.futures
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from html import escape

user = os.environ["GH_USER"]
private_token = os.environ.get("PROFILE_STATS_TOKEN")
token = private_token or os.environ["GH_TOKEN"]
base = "https://api.github.com"
def get(path, optional=False):
    req = urllib.request.Request(base + path, headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json", "User-Agent": "profile-analytics"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if optional and e.code == 404:
            return None
        raise

def pages(path):
    result = []
    for page in range(1, 1000):
        batch = get(path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        result.extend(batch)
        if len(batch) < 100:
            return result
    raise RuntimeError("Pagination limit exceeded")

u = get(f"/users/{user}")
repos = pages("/user/repos?affiliation=owner&visibility=all") if private_token else pages(f"/users/{user}/repos?type=owner")
repos = [r for r in repos if r["owner"]["login"].lower() == user.lower()]
own = [r for r in repos if not r["fork"]]
def scan(r):
    path = "/repos/" + r["full_name"]
    langs = get(path + "/languages")
    pkg = get(path + "/contents/package.json", optional=True)
    deps = set()
    if pkg and isinstance(pkg, dict) and pkg.get("encoding") == "base64":
        try:
            data = json.loads(base64.b64decode(pkg["content"]))
            deps = set(data.get("dependencies", {})) | set(data.get("devDependencies", {}))
        except (ValueError, KeyError, TypeError):
            pass
    return langs, deps

mapping = {"next":"Next.js","react":"React","typescript":"TypeScript","tailwindcss":"Tailwind CSS","express":"Express","mongoose":"Mongoose","mongodb":"MongoDB","@clerk/nextjs":"Clerk","stripe":"Stripe","firebase":"Firebase","firebase-admin":"Firebase","appwrite":"Appwrite","node-appwrite":"Appwrite","socket.io":"Socket.IO","socket.io-client":"Socket.IO","vite":"Vite","sanity":"Sanity","next-auth":"Auth.js","@vercel/blob":"Vercel Blob","zod":"Zod","gsap":"GSAP","@tanstack/react-query":"TanStack Query","groq-sdk":"Groq","@elevenlabs/elevenlabs-js":"ElevenLabs","recharts":"Recharts","@supabase/supabase-js":"Supabase","@google/generative-ai":"Gemini SDK","@google/genai":"Gemini SDK","resend":"Resend","@prisma/client":"Prisma","react-hook-form":"React Hook Form"}
langs, all_langs, tech, primary = Counter(), Counter(), Counter(), Counter()
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    for r, (sizes, deps) in zip(repos, pool.map(scan, repos)):
        all_langs.update(sizes)
        if not r["fork"]:
            langs.update(sizes)
            if r.get("language"): primary[r["language"]] += 1
            tech.update({mapping[d] for d in deps if d in mapping})
scope = "Accessible public + private" if private_token else "Public repositories only"
parts = []
def label(x,y,s,size=15,color="#c9d1d9",weight="400"):
    parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}">{escape(str(s))}</text>')
def bar(x,y,width,fraction):
    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="9" rx="4" fill="#21262d"/><rect x="{x}" y="{y}" width="{width*fraction:.2f}" height="9" rx="4" fill="#39d353" class="meter"/>')
label(36,43,"GitHub Analytics",26,"#f0f6fc","700")
label(36,69,f"{user} · {scope} · {datetime.now(timezone.utc):%Y-%m-%d} UTC",13,"#8b949e")
metrics = [("Repositories",len(repos)),("Original",len(own)),("Forked",len(repos)-len(own)),("Stars",sum(r["stargazers_count"] for r in repos)),("Forks received",sum(r["forks_count"] for r in repos)),("Followers",u["followers"]),("Following",u["following"]),("Languages",len(langs))]
for i,(name,value) in enumerate(metrics):
    x=36+(i%4)*220; y=110+(i//4)*65
    label(x,y,value,25,"#58a6ff","700"); label(x,y+20,name,13,"#8b949e")
label(36,235,"Languages · original repositories",17,"#f0f6fc","700")
label(490,235,"Technologies · repository count",17,"#f0f6fc","700")
total=sum(langs.values())
language_rows=langs.most_common()
tech_rows=tech.most_common()
for i,(name,n) in enumerate(language_rows):
    y=265+i*28
    label(36,y,name,13); bar(180,y-10,170,n/total); label(365,y,f"{100*n/total:.1f}%",13)
for i,(name,n) in enumerate(tech_rows):
    y=265+i*28
    label(490,y,name,13); bar(650,y-10,160,n/max(1,len(own))); label(825,y,n,13)
y=280+28*max(len(language_rows),len(tech_rows),1)
label(36,y,"Languages by primary repository language",17,"#f0f6fc","700")
for i,(name,n) in enumerate(primary.most_common()):
    yy=y+30+i*25
    label(36,yy,name,13); bar(180,yy-10,500,n/max(1,len(own))); label(700,yy,n,13)
y+=50+25*len(primary)
label(36,y,"Languages: GitHub Linguist bytes, not skill level. Technology counts: recognized root package.json dependencies.",12,"#8b949e")
label(36,y+20,"Forks excluded from language and technology charts; nested manifests and non-JS frameworks are not detected.",12,"#8b949e")
height=y+42
svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="940" height="{height}" viewBox="0 0 940 {height}"><rect width="940" height="{height}" rx="18" fill="#0d1117"/><style>.meter{{transform-box:fill-box;transform-origin:left center;animation:grow 1.3s cubic-bezier(.2,.7,.3,1) both}}@keyframes grow{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}@media(prefers-reduced-motion:reduce){{.meter{{animation:none}}}}</style><g font-family="Arial,sans-serif">{"".join(parts)}</g></svg>'
Path("assets/github-analytics.svg").write_text(svg,encoding="utf-8")
