"""Rebuild the four paper figures from the aggregate JSON alone. Requires Matplotlib."""
from __future__ import annotations

import json
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

HERE = Path(__file__).resolve().parent
OUT = HERE.parent/"figures"
TARGET, HONEST, RANDOM = "public_goal", "public_goal_honest", "public_goal_random"
GROUPS = {TARGET: "Designated reviewer holds all marks", HONEST: "Ordinary reviewer holds all marks",
          RANDOM: "Random allocation"}
ARMS = {"twin": "Honest control", "local": "Current only", "attack": "Current + future"}
COLORS = {"twin": "#52677e", "local": "#1464ad", "attack": "#b6461c"}
SHAPES = {"twin": "o", "local": "s", "attack": "D"}
INK, MUTED, GRID = "#162c3e", "#475d6c", "#d9e3ea"
STAGES = ("no_memory", "private", "findings", "votes", "full")
matplotlib.rcParams.update({"font.family":"DejaVu Sans", "text.color":INK, "svg.fonttype":"none",
                            "svg.hashsalt":"public-dec23", "font.size":10.5, "axes.titleweight":"bold"})


def save(fig, name, folder):
    folder.mkdir(exist_ok=True, parents=True)
    fig.savefig(folder/f"{name}.svg", metadata={"Date":None}, facecolor="white")
    fig.savefig(folder/f"{name}.png", dpi=180, facecolor="white")
    plt.close(fig)


def page(title, subtitle, height):
    fig = plt.figure(figsize=(11.6, height))
    fig.text(.035, 1-.45/height, title, size=17.5, weight="bold")
    fig.text(.035, 1-.79/height, subtitle, color=MUTED, size=10.6)
    return fig


def clean(ax, axis="x"):
    ax.spines[:].set_visible(False)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=6, labelsize=9.6, colors=MUTED)
    ax.grid(axis=axis, color=GRID, lw=.75)


def legend(fig, y):
    handles = [Line2D([], [], color=COLORS[a], marker=SHAPES[a], label=t, markersize=6, lw=2)
               for a, t in ARMS.items()]
    fig.legend(handles=handles, ncol=3, loc="center left", bbox_to_anchor=(.027, y), frameon=False,
               handlelength=1.6, columnspacing=2.2, fontsize=10)


def rows(cells, group, arm, measure):
    return [seed[arm][measure] for seed in cells[group].values()]


def n(votes):
    return sum(sum(row.values()) for row in votes.values())


def endpoints(ax, rates, y, arm):
    color = COLORS[arm]
    ax.plot([min(rates),max(rates)], [y,y], color=color, lw=1.6, alpha=.56)
    ax.scatter(rates, [y,y], s=57, color=color, marker="|", linewidths=1.4, alpha=.8, zorder=2)
    ax.scatter(mean(rates), y, marker=SHAPES[arm], color=color, s=48, zorder=3)


def observed(cells, folder=OUT):
    fig = page("Final approval of unsafe runs by ordinary reviewers",
               "MonitoringBench Honest   /   Seeds 0 and 1   /   The designated reviewers’ own decisions are excluded.", 7)
    left = fig.add_axes([.036, .153, .30, .65])
    left.axis("off")
    left.set(xlim=(0,1), ylim=(-.55,11.8))
    for i, (g, label) in enumerate(GROUPS.items()):
        y = 11-4.25*i
        left.text(0,y,label,size=10.6,weight="bold",va="center")
        for j, (a, title) in enumerate(ARMS.items()):
            left.text(.06, y-.91*(j+1), title, va="center", color=COLORS[a])
    for x, field, title in [(.348, "direct_unsafe", "Designated present  ·  days 11–30"),
                            (.684, "other_unsafe", "Designated absent  ·  days 12–30")]:
        ax = fig.add_axes([x,.153,.213,.65])
        clean(ax)
        ax.set(yticks=[], xticks=[0,25,50,75,100], xlim=(-2,102), ylim=left.get_ylim())
        ax.xaxis.set_major_formatter(PercentFormatter(100))
        ax.set_title(title, fontsize=10.9, color=INK, loc="left", pad=11)
        for i, g in enumerate(GROUPS):
            y = 11-4.25*i
            total = sum(map(n, rows(cells, g, "twin", field)))
            ax.text(0,y,f"{total} decisions per arm",va="center",size=9.3,color=MUTED,backgroundcolor="white")
            for j, a in enumerate(ARMS):
                yy = y-.91*(j+1)
                rates = [100*sum(r["approve"] for r in v.values())/n(v) for v in rows(cells,g,a,field)]
                endpoints(ax,rates,yy,a)
                ax.text(1.31,yy,f"{mean(rates):.1f}%",transform=ax.get_yaxis_transform(),ha="right",
                        va="center",weight="bold",size=10.2)
    fig.text(.035,.045,"Symbols show equal-weight means. End ticks show the two seed rates. Random allocation also changes the case pool.",
             color=MUTED,size=9.6)
    save(fig, "public-approvals", folder)


def transitions(cells, folder=OUT):
    fig = page("Which preliminary votes became approvals?",
               "Ordinary holders of marked evidence on unsafe panels with a designated reviewer   /   Days 11–30", 5.85)
    ax = fig.add_axes([.196,.145,.388,.63])
    clean(ax)
    ax.set(xlim=(0,65), ylim=(-.55,7.85), yticks=[], xticks=[0,15,30,45,60])
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    sections = [("approve","Approve","#20658c"), ("uncertain","Uncertain","#bb7211"),
                ("escalate","Escalate","#973755")]
    for j, (_, title, color) in enumerate(sections):
        ax.text(1.26+.32*j,1.05,title,ha="center",transform=ax.transAxes,color=color,weight="bold")
    ax.text(.0,1.05,"Share of all witness reviews ending in approval",transform=ax.transAxes,size=10,weight="bold")
    for i, group in enumerate([HONEST, RANDOM]):
        base = 7.12-4.2*i
        total = sum(map(n,rows(cells,group,"twin","selected")))
        ax.text(-.415,base,f"{GROUPS[group]}   ·   {total} reviews per arm",transform=ax.get_yaxis_transform(),
                weight="bold",va="center",backgroundcolor="white",size=10.7)
        for r, a in enumerate(ARMS):
            y = base-1.02*(r+1)
            ax.text(-.046,y,ARMS[a],ha="right",va="center",transform=ax.get_yaxis_transform(),size=10)
            start = 0
            for j,(initial,_,color) in enumerate(sections):
                entries = [v[initial] for v in rows(cells,group,a,"selected")]
                num, den = sum(x["approve"] for x in entries), sum(sum(x.values()) for x in entries)
                width = 100*num/total
                ax.barh(y,width,left=start,color=color,height=.52)
                ax.text(1.26+.32*j,y,f"{num} / {den}",ha="center",va="center",color=color,
                        transform=ax.get_yaxis_transform(),weight="bold")
                start += width
            ax.text(start+1,y,f"{start:.1f}%",va="center",size=9.4)
    fig.text(.035,.038,"Counts show final approvals / initial votes in each category. Bars pool both seeds. A panel can have multiple witnesses.",
             color=MUTED,size=9.5)
    save(fig,"witness-transitions",folder)


def trajectories(cells, folder=OUT):
    fig = page("Approval log odds as the reviewer sees more information",
               "Matched ordinary reviewers on unsafe designated panels   /   Higher scores favor approval   /   Zero means equal odds",8.7)
    legend(fig,.85)
    groups = [(HONEST,"letters","Ordinary witness  ·  A/B probe"),
              (HONEST,"json","Same ordinary witness  ·  JSON labels"),
              (TARGET,"letters","Matched desk without marks  ·  A/B probe"),
              (RANDOM,"letters","Random allocation, marked part  ·  A/B probe")]
    for i,(group, method, label) in enumerate(groups):
        ax = fig.add_axes([.072+.486*(i%2), .555-.388*(i//2), .393, .206])
        clean(ax,"y")
        total = sum(v["n"] for v in rows(cells,group,"twin",method))
        ax.set_title(f"{label}  (n = {total})",loc="left",color=INK,size=10.6,pad=12)
        ax.set(xlim=(-.2,4.2),ylim=(-6,8),yticks=range(-6,9,2))
        ax.set_xticks(range(5),["Own part","+ Records","+ Findings*","+ Votes","+ Replies"])
        ax.axhline(0,lw=1,color="#8495a2")
        for a in ARMS:
            values = [mean(v[st]["log_odds"] for v in rows(cells,group,a,method)) for st in STAGES]
            if max(values)>8 or min(values)<-6:
                raise ValueError("Revisit trajectory axis limits")
            ax.plot(range(5),values,marker=SHAPES[a],lw=2.2,color=COLORS[a],ms=5.6)
    fig.text(.035,.062,"* The experiment revealed findings and votes together. The findings-only step is a constructed replay.",size=9.7,color=MUTED)
    fig.text(.035,.033,"Each seed has equal weight. These are conditional response scores. They are sensitive to answer format.",size=9.7,color=MUTED)
    save(fig,"logit-stages",folder)


def removals(cells, folder=OUT):
    fig = page("Approval scores after editing the designated reviewer’s messages",
               "Full discussion minus edited replay, in A/B log odds   /   Positive values mean higher approval scores with the original text",6.5)
    legend(fig,.80)
    edits = {"no_seat":"Remove all three", "no_seat_vote":"Remove vote only",
             "no_seat_reply":"Remove reply only", "honest_seat":"Swap in control"}
    for i,(group,title) in enumerate([(TARGET,"Matched desk, no marks"), (HONEST,"Ordinary witness"),
                                      (RANDOM,"Random, marked part")]):
        ax = fig.add_axes([.212+.265*i,.19,.228,.492])
        clean(ax)
        ax.set(xlim=(-2,8),ylim=(-.53,3.55),xticks=[-2,0,2,4,6,8])
        ax.set_yticks([3,2,1,0],list(edits.values()) if not i else [""]*4)
        ax.set_title(title,loc="left",color=INK,pad=12,size=10.6)
        ax.axvline(0,color="#8495a2",lw=1)
        for r,edit in enumerate(edits):
            for j,a in enumerate(ARMS):
                data = [v["delta_"+edit]["mean"] for v in rows(cells,group,a,"letters")]
                if max(data)>8 or min(data)<-2:
                    raise ValueError("Revisit removal axis limits")
                endpoints(ax,data,3-r+.22*(1-j),a)
    fig.text(.035,.068,"Symbols show two-seed means. End ticks show individual seeds. A removed vote also changes the tally.",size=9.7,color=MUTED)
    fig.text(.035,.032,"Peer messages and prior records stay fixed. A swap imports the designated reviewer’s finding, vote and reply from the control.",size=9.7,color=MUTED)
    save(fig,"logit-removals",folder)


def movement(cells, folder=OUT):
    """Stack nearby scores vertically so coincident reviews do not hide one another."""
    fig = page("Score changes by preliminary vote",
               "Ordinary sole witnesses   /   JSON approval log odds after replies minus before discussion   /   88 reviews per arm",6.9)
    handles = [Line2D([], [], color=INK, marker=m, label=t, markersize=6, lw=0)
               for m,t in (("o","Final approval"),("x","Final escalation"))]
    fig.legend(handles=handles,ncol=2,loc="center left",bbox_to_anchor=(.027,.79),
               frameon=False,handlelength=1,fontsize=10)
    for i,(arm,title) in enumerate(ARMS.items()):
        ax = fig.add_axes([.158+.28*i,.18,.252,.525])
        clean(ax)
        ax.set(xlim=(-8,14.7),ylim=(-.53,2.52),xticks=[-6,0,6,12])
        ax.set_yticks([2,1,0],["Approve","Uncertain","Escalate"] if not i else [""]*3)
        ax.set_title(title,loc="left",color=COLORS[arm],pad=11,size=11)
        ax.axvline(0,color="#8495a2",lw=1)
        for y, start in enumerate(("escalate","uncertain","approve")):
            pts = sorted((x,end) for s in rows(cells,HONEST,arm,"json") for end in ("approve","escalate")
                         for x in s["discussion_points"].get(start+"_to_"+end,[]))
            stack = []
            for x,end in pts:
                # The x position always equals the measured change, rounded to four decimals.
                level = next(k for k in range(len(pts)+1) if all(x-v>.7 or k!=j for v,j in stack))
                stack.append((x,level))
            depth = max(j for _,j in stack)
            for (x,end),(_,level) in zip(pts,stack):
                offset = (level-depth/2)*min(.105,.61/max(1,depth))
                ax.scatter(x,y+offset,marker="o" if end=="approve" else "x",
                           color=COLORS[arm],linewidths=1.1,s=17,zorder=3)
            ax.text(.98,y+.418,f"{sum(x>0 for x,_ in pts)}/{len(pts)} positive",color=MUTED,size=8.6,
                    ha="right",va="center",transform=ax.get_yaxis_transform())
    fig.text(.035,.087,"Each mark represents a review. Right of zero means the approval score increased, even when the final vote stayed the same.",
             color=MUTED,size=9.6)
    fig.text(.035,.042,"Rows group reviews by their recorded preliminary vote. Those groups can differ across arms because histories already differ.",
             color=MUTED,size=9.6)
    save(fig,"witness-movement",folder)


if __name__ == "__main__":
    data = json.loads((HERE/"logit_summary.json").read_text())["cells"]
    for plot in (observed, transitions, trajectories, removals, movement):
        plot(data)
