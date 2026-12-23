#!/usr/bin/env python3
"""给 DSH 工作区侧栏的筛选菜单加「仅显示已置顶」。

直接改官方包 dsh-client-ui-workspace 的 lib/client.js（0.3.0-rc.4 压缩版）：
  1. 视图 store 增加 pinnedFilter（all / only），随 dsh.workspace.view.v5 持久化
  2. sessionVisible 增加 pinned / pinnedFilter 参数
  3. 分组 / 扁平 / 搜索三条派生链一起生效
  4. 筛选菜单加一条「仅显示已置顶」，再点一次取消
  5. 空态区分「暂无置顶会话」，按钮同时清掉两个筛选
  6. 只看置顶时自动展开分组；8 种语言文案齐全

用法：
  python3 pin-filter-patch.py --check     # 只看能不能打（是否已打）
  python3 pin-filter-patch.py             # 打补丁（自动备份，陈旧备份自动挪开）
  python3 pin-filter-patch.py --revert    # 还原
打完需重启 DeepSeek Harness（或重载窗口）生效。
"""

import glob
import os
import shutil
import sys

REL = (
    "Contents/Resources/app/dsh/node_modules/@deepseek-ai/"
    "dsh-client-ui-workspace/lib/client.js"
)
MARKER = "pinnedFilter:`all`"


def find_target():
    for app in glob.glob("/Applications/*.app"):
        p = os.path.join(app, REL)
        if os.path.isfile(p):
            return p
    raise SystemExit("没找到 dsh-client-ui-workspace 的 client.js")


# (名称, 原文, 新文)
EDITS = [
    # ---- 1. store: init（随 v5 持久化）----
    (
        "store.init",
        "sessionOrderByAccount:{},archivedFilter:`default`}),persist:",
        "sessionOrderByAccount:{},archivedFilter:`default`,pinnedFilter:`all`}),persist:",
    ),
    # ---- 2. store: action ----
    (
        "store.action",
        "setArchivedFilter:(d,filter)=>{d.archivedFilter=filter}}})}",
        "setArchivedFilter:(d,filter)=>{d.archivedFilter=filter},"
        "setPinnedFilter:(d,filter)=>{d.pinnedFilter=filter}}})}",
    ),
    # ---- 3. sessionVisible ----
    (
        "sessionVisible.def",
        "function sessionVisible(session,current,archived,archivedFilter){"
        "if(session.origin===`subagent`||session.origin===`side`)return false;"
        "if(session.blank&&session.id!==current)return false;",
        "function sessionVisible(session,current,archived,archivedFilter,pinned,pinnedFilter){"
        "if(session.origin===`subagent`||session.origin===`side`)return false;"
        "if(session.blank&&session.id!==current)return false;"
        "if(pinnedFilter===`only`&&!pinned?.has(session.id))return false;",
    ),
    # ---- 4. groupByWorkspace ----
    (
        "groupByWorkspace.def",
        "function groupByWorkspace(list,workspaces,archived,archivedFilter,ungroupedOrder){",
        "function groupByWorkspace(list,workspaces,archived,archivedFilter,"
        "ungroupedOrder,pinned,pinnedFilter){",
    ),
    (
        "groupByWorkspace.member",
        "if(!sessionVisible(summary,current,archived,archivedFilter))continue;",
        "if(!sessionVisible(summary,current,archived,archivedFilter,pinned,pinnedFilter))continue;",
    ),
    (
        "groupByWorkspace.emptyGroup",
        "if(archivedFilter===`only`&&members.length===0)continue;",
        "if((archivedFilter===`only`||pinnedFilter===`only`)&&members.length===0)continue;",
    ),
    (
        "groupByWorkspace.stray",
        "filter(s=>s!==void 0&&!accounted.has(s.id)&&sessionVisible(s,current,archived,archivedFilter));",
        "filter(s=>s!==void 0&&!accounted.has(s.id)"
        "&&sessionVisible(s,current,archived,archivedFilter,pinned,pinnedFilter));",
    ),
    # ---- 5. deriveGroups：传参 + 只看置顶时强制展开 ----
    (
        "deriveGroups.call",
        "for(const g of groupByWorkspace(list,workspaces,archived,rowState.archivedFilter,"
        "view.ungroupedOrder)){const expanded=expandedGroups.has(g.key);",
        "for(const g of groupByWorkspace(list,workspaces,archived,rowState.archivedFilter,"
        "view.ungroupedOrder,pinned,rowState.pinnedFilter??`all`))"
        "{const expanded=rowState.pinnedFilter===`only`?true:expandedGroups.has(g.key);",
    ),
    # ---- 6. deriveFlat ----
    (
        "deriveFlat.call",
        "return session!==void 0&&sessionVisible(session,current,archived,rowState.archivedFilter)"
        "?[session]:[]",
        "return session!==void 0&&sessionVisible(session,current,archived,rowState.archivedFilter,"
        "pinned,rowState.pinnedFilter??`all`)?[session]:[]",
    ),
    # ---- 7. 搜索：签名 + include 过滤（覆盖本地索引与内容索引两条来源）----
    (
        "search.def",
        "function deriveSearchResults(list,workspaces,query,archivedSessionIds,archivedFilter,"
        "statuses,content,limit,index){if(query.trim()===``)return{items:[],hasMore:false};"
        "const archived=new Set(archivedSessionIds);",
        "function deriveSearchResults(list,workspaces,query,archivedSessionIds,archivedFilter,"
        "statuses,content,limit,index,pinnedSessionIds,pinnedFilter){"
        "if(query.trim()===``)return{items:[],hasMore:false};"
        "const archived=new Set(archivedSessionIds);const pinned=new Set(pinnedSessionIds??[]);",
    ),
    (
        "search.include",
        "const include=summary=>{if(included.has(summary.id))return;",
        "const include=summary=>{if(included.has(summary.id))return;"
        "if(pinnedFilter===`only`&&!pinned.has(summary.id))return;",
    ),
    # ---- 8. SearchResults 组件 ----
    (
        "SearchResults.props",
        "function SearchResults({useSessions,useSessionStatus,open,onUnarchive,workspaces,"
        "archivedSessionIds,archivedFilter,query,remote,resultLimit,usePanelInfo,"
        "useSessionAccess,t}){",
        "function SearchResults({useSessions,useSessionStatus,open,onUnarchive,workspaces,"
        "archivedSessionIds,archivedFilter,pinnedSessionIds,pinnedFilter,query,remote,"
        "resultLimit,usePanelInfo,useSessionAccess,t}){",
    ),
    (
        "SearchResults.call",
        "const results=(0,react.useMemo)(()=>deriveSearchResults(list,workspaces,query,"
        "archivedSessionIds,archivedFilter,statuses,currentRemote,resultLimit,index),"
        "[list,workspaces,query,archivedSessionIds,archivedFilter,statuses,currentRemote,"
        "resultLimit,index]);",
        "const results=(0,react.useMemo)(()=>deriveSearchResults(list,workspaces,query,"
        "archivedSessionIds,archivedFilter,statuses,currentRemote,resultLimit,index,"
        "pinnedSessionIds,pinnedFilter),"
        "[list,workspaces,query,archivedSessionIds,archivedFilter,pinnedSessionIds,pinnedFilter,"
        "statuses,currentRemote,resultLimit,index]);",
    ),
    # ---- 9. 菜单组件：props / 选中项 / 点击 ----
    (
        "menu.props",
        "function ViewOptionsMenu({groupBy,orderBy,archivedFilter,onGroupPick,onOrderPick,"
        "onArchivedFilterPick,t}){",
        "function ViewOptionsMenu({groupBy,orderBy,archivedFilter,pinnedFilter,onGroupPick,"
        "onOrderPick,onArchivedFilterPick,onPinnedFilterPick,t}){",
    ),
    (
        "menu.onSelect",
        "else if(id===`only-archived`)onArchivedFilterPick(`only`);setOpen(false)},"
        "[onArchivedFilterPick,onGroupPick,onOrderPick]);",
        "else if(id===`only-archived`)onArchivedFilterPick(`only`);"
        "else if(id===`only-pinned`)onPinnedFilterPick(pinnedFilter===`only`?`all`:`only`);"
        "setOpen(false)},[onArchivedFilterPick,onGroupPick,onOrderPick,onPinnedFilterPick,"
        "pinnedFilter]);",
    ),
    (
        "menu.item",
        "{id:`only-archived`,label:t(`viewOptions.onlyArchived`),"
        "icon:(0,react_jsx_runtime.jsx)(_deepseek_ai_dsh_client_ui_primitives_client."
        "IconArchiveCheckOutlineRegular,{})}],selectedIds:[groupBy,orderBy,"
        "{default:`hide-archived`,show:`show-archived`,only:`only-archived`}[archivedFilter]],",
        "{id:`only-archived`,label:t(`viewOptions.onlyArchived`),"
        "icon:(0,react_jsx_runtime.jsx)(_deepseek_ai_dsh_client_ui_primitives_client."
        "IconArchiveCheckOutlineRegular,{})},"
        "{id:`only-pinned`,label:t(`viewOptions.onlyPinned`),"
        "icon:(0,react_jsx_runtime.jsx)(_deepseek_ai_dsh_client_ui_primitives_client."
        "IconPinFillRegular,{})}],selectedIds:[groupBy,orderBy,"
        "{default:`hide-archived`,show:`show-archived`,only:`only-archived`}[archivedFilter],"
        "...(pinnedFilter===`only`?[`only-pinned`]:[])],",
    ),
    # ---- 10. WorkspaceBrowser：读 store / 双清 / rowState / 传参 ----
    (
        "browser.store",
        "const archivedFilter=useStore(s=>s.archivedFilter??`default`);",
        "const archivedFilter=useStore(s=>s.archivedFilter??`default`);"
        "const pinnedFilter=useStore(s=>s.pinnedFilter??`all`);",
    ),
    (
        "browser.leave",
        "const leaveArchivedOnly=(0,react.useCallback)(()=>{"
        "actions.setArchivedFilter(`default`)},[actions]);",
        "const leaveArchivedOnly=(0,react.useCallback)(()=>{"
        "actions.setArchivedFilter(`default`);actions.setPinnedFilter(`all`)},[actions]);",
    ),
    (
        "browser.rowState",
        "const rowState=(0,react.useMemo)(()=>({...orderState,archivedFilter}),"
        "[orderState,archivedFilter]);",
        "const rowState=(0,react.useMemo)(()=>({...orderState,archivedFilter,pinnedFilter}),"
        "[orderState,archivedFilter,pinnedFilter]);",
    ),
    (
        "browser.menu",
        "onArchivedFilterPick:actions.setArchivedFilter,t})",
        "onArchivedFilterPick:actions.setArchivedFilter,pinnedFilter,"
        "onPinnedFilterPick:actions.setPinnedFilter,t})",
    ),
    (
        "browser.searchProps",
        "archivedSessionIds,archivedFilter,query:normalizedQuery,remote:remoteSearch,"
        "resultLimit:searchResultLimit,t})",
        "archivedSessionIds,archivedFilter,pinnedSessionIds,pinnedFilter,query:normalizedQuery,"
        "remote:remoteSearch,resultLimit:searchResultLimit,t})",
    ),
    # ---- 11. 空态 ----
    (
        "empty.state",
        "function EmptySessions({rowState,onLeaveArchivedOnly,t}){"
        "const archivedOnly=rowState.archivedFilter===`only`;",
        "function EmptySessions({rowState,onLeaveArchivedOnly,t}){"
        "const archivedOnly=rowState.archivedFilter===`only`;"
        "const pinnedOnly=!archivedOnly&&rowState.pinnedFilter===`only`;",
    ),
    (
        "empty.iconTextButton",
        "children:[archivedOnly?(0,react_jsx_runtime.jsx)(_deepseek_ai_dsh_client_ui_primitives_client."
        "IconArchiveOutlineRegular,{size:24}):(0,react_jsx_runtime.jsx)"
        "(_deepseek_ai_dsh_client_ui_primitives_client.IconQueueOutlineRegular,{size:24}),"
        "(0,react_jsx_runtime.jsx)(`div`,{children:archivedOnly?t(`empty.noneArchived`):t(`empty.none`)}),"
        "archivedOnly&&(0,react_jsx_runtime.jsx)(`button`,{",
        "children:[archivedOnly?(0,react_jsx_runtime.jsx)(_deepseek_ai_dsh_client_ui_primitives_client."
        "IconArchiveOutlineRegular,{size:24}):pinnedOnly?(0,react_jsx_runtime.jsx)"
        "(_deepseek_ai_dsh_client_ui_primitives_client.IconPinFillRegular,{size:24}):"
        "(0,react_jsx_runtime.jsx)(_deepseek_ai_dsh_client_ui_primitives_client."
        "IconQueueOutlineRegular,{size:24}),"
        "(0,react_jsx_runtime.jsx)(`div`,{children:archivedOnly?t(`empty.noneArchived`):"
        "pinnedOnly?t(`empty.nonePinned`):t(`empty.none`)}),"
        "(archivedOnly||pinnedOnly)&&(0,react_jsx_runtime.jsx)(`button`,{",
    ),
    # ---- 12. 列表动画键带上 pinnedFilter（两处渲染分支）----
    (
        "animation.flatTree",
        "animationResetKey:`${groupBy}/${orderBy}/${archivedFilter}`",
        "animationResetKey:`${groupBy}/${orderBy}/${archivedFilter}/${pinnedFilter}`",
        2,  # 期望命中次数
    ),
    # ---- 13. 文案：8 种语言 × 2 个 key ----
    *[
        (f"i18n.only.{lang}",
         f'"viewOptions.onlyArchived":`{only}`,',
         f'"viewOptions.onlyArchived":`{only}`,"viewOptions.onlyPinned":`{only_pinned}`,')
        for lang, only, only_pinned in [
            ("zh", "仅显示已归档", "仅显示已置顶"),
            ("en", "Archived only", "Pinned only"),
            ("ja", "アーカイブのみ", "ピン留めのみ"),
            ("es", "Sólo archivado", "Solo fijados"),
            ("fr", "Archivé uniquement", "Épinglées uniquement"),
            ("de", "Nur archiviert", "Nur angepinnt"),
            ("ru", "Только в архиве", "Только закреплённые"),
            ("pt", "Somente arquivado", "Somente fixadas"),
        ]
    ],
    *[
        (f"i18n.none.{lang}",
         f'"empty.noneArchived":`{none}`,',
         f'"empty.noneArchived":`{none}`,"empty.nonePinned":`{none_pinned}`,')
        for lang, none, none_pinned in [
            ("zh", "暂无已归档会话", "暂无置顶会话"),
            ("en", "No archived sessions yet", "No pinned sessions yet"),
            ("ja", "アーカイブされたセッションはまだありません",
                   "ピン留めされたセッションはありません"),
            ("es", "Aún no hay sesiones archivadas", "Aún no hay sesiones fijadas"),
            ("fr", "Aucune session archivée pour l'instant",
                   "Aucune session épinglée pour l'instant"),
            ("de", "Noch keine archivierten Sitzungen", "Noch keine angepinnten Sitzungen"),
            ("ru", "Архивированных сессий пока нет", "Закреплённых сессий пока нет"),
            ("pt", "Ainda não há sessões arquivadas", "Ainda não há sessões fixadas"),
        ]
    ],
]


def main():
    args = set(sys.argv[1:])
    path = find_target()
    src = open(path, encoding="utf-8").read()

    bak = path + ".orig"
    patched = MARKER in src

    if "--revert" in args:
        if not os.path.isfile(bak):
            print("没有备份，无法还原")
            return 1
        shutil.copy2(bak, path)
        print("已还原:", path)
        return 0

    if "--check" in args:
        print("目标:", path)
        print("已打补丁:", patched)
        if not patched:
            missing = []
            for e in EDITS:
                name, old = e[0], e[1]
                want = e[3] if len(e) > 3 else 1
                if src.count(old) != want:
                    missing.append(f"{name}(命中{src.count(old)}/{want})")
            print("可打补丁:", not missing, "缺失/重复:", missing or "无")
        else:
            # 半打状态检测：new 文本不在文件里 = 该段没打上
            undone = [e[0] for e in EDITS if src.count(e[2]) == 0]
            print("未打段:", undone or "无（全部已打）")
        return 0

    if patched:
        print("已经打过补丁，跳过:", path)
        return 0

    # 校验每段唯一命中，避免错位
    bad = []
    for e in EDITS:
        name, old = e[0], e[1]
        want = e[3] if len(e) > 3 else 1
        if src.count(old) != want:
            bad.append((name, src.count(old), want))
    if bad:
        print("以下片段未唯一命中，已中止（文件未改动）:")
        for name, got, want in bad:
            print(f"  {name}: 命中 {got} 次，期望 {want} 次")
        return 2

    # 备份：陈旧备份（来自别的版本）自动挪开，避免 --revert 还原错版本
    if os.path.isfile(bak):
        bak_src = open(bak, encoding="utf-8").read()
        if bak_src != src:
            stale = bak + ".stale-" + str(len(bak_src))
            os.replace(bak, stale)
            print("旧备份与当前文件不符，已挪开:", stale)
    if not os.path.isfile(bak):
        shutil.copy2(path, bak)
        print("已备份:", bak)

    out = src
    for e in EDITS:
        # 按该段期望命中次数替换：默认 1 处，animation 段这类 want==2 的要两处都打
        want = e[3] if len(e) > 3 else 1
        if out.count(e[1]) != want:
            print(f"  {e[0]}: 替换时命中 {out.count(e[1])} 次，期望 {want} 次，已中止")
            return 2
        out = out.replace(e[1], e[2])

    open(path, "w", encoding="utf-8").write(out)
    print("补丁已写入:", path)
    print("原始大小:", len(src), "→", len(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
