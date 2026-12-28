# -*- coding: utf-8 -*-
"""HTML for the local control panel (kept separate from server code)."""

HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/png" href="/icon.png?v=1">
<link rel="apple-touch-icon" href="/icon.png?v=1">
<title>秦时明月小助手</title>
<style>
  :root{
    --sidebar:#172536;--sidebar2:#1e3044;--blue:#2f6fed;--blue2:#1f5bd7;
    --bg:#f3f6fa;--card:#ffffff;--text:#1f2d3d;--muted:#7b8a9a;--line:#e5ebf2;
    --green:#16a36a;--red:#df5361;--gold:#e9a91f;--log:#0d1824;
  }
  *{box-sizing:border-box}
  html,body{height:100%}
  body{margin:0;background:var(--bg);color:var(--text);font-family:"Microsoft YaHei UI","Microsoft YaHei",system-ui,sans-serif}
  button{font-family:inherit}
  .app{display:flex;min-height:100vh}
  .sidebar{width:222px;background:linear-gradient(180deg,var(--sidebar),var(--sidebar2));color:#dbe7f3;display:flex;flex-direction:column;position:fixed;inset:0 auto 0 0;z-index:10}
  .brand{display:flex;align-items:center;gap:11px;padding:22px 18px 18px;border-bottom:1px solid rgba(255,255,255,.08)}
  .brand-mark{width:42px;height:42px;border-radius:50%;object-fit:contain;background:transparent;display:block;flex:none;box-shadow:0 6px 16px rgba(240,180,41,.25)}
  .brand-name{font-size:15px;font-weight:700;letter-spacing:.5px}
  .brand-sub{font-size:9px;color:#8fa6bd;letter-spacing:1.6px;margin-top:3px}
  nav{padding:14px 10px;flex:1}
  .nav-item{width:100%;display:flex;align-items:center;gap:10px;border:0;background:transparent;color:#aebfd0;text-align:left;padding:11px 12px;border-radius:9px;font-size:14px;cursor:pointer;margin-bottom:4px}
  .nav-item:hover{background:rgba(255,255,255,.06);color:#fff}
  .nav-item.active{background:linear-gradient(90deg,rgba(47,111,237,.95),rgba(47,111,237,.62));color:#fff;box-shadow:0 6px 16px rgba(47,111,237,.25)}
  .nav-item .ico{width:20px;text-align:center;font-size:15px}
  .side-bottom{padding:14px 16px 18px;border-top:1px solid rgba(255,255,255,.08)}
  .side-version{font-size:11px;color:#8097ad;margin-bottom:9px}
  .side-close{width:100%;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.04);color:#c8d7e6;border-radius:8px;padding:8px;font-size:12px;cursor:pointer}
  .side-close:hover{background:rgba(255,255,255,.1)}
  .side-update{width:100%;border:1px solid rgba(90,160,255,.35);background:rgba(47,111,237,.18);color:#dbe9ff;border-radius:8px;padding:8px;font-size:12px;cursor:pointer;margin-bottom:8px}
  .side-update:hover{background:rgba(47,111,237,.32)}
  .modal{position:fixed;inset:0;background:rgba(10,18,28,.55);display:none;align-items:center;justify-content:center;z-index:50;padding:20px}
  .modal.show{display:flex}
  .modal-card{width:min(620px,100%);max-height:80vh;overflow:auto;background:#fff;border-radius:14px;box-shadow:0 24px 70px rgba(0,0,0,.28);padding:22px 24px}
  .modal-card h2{margin:0 0 4px;font-size:19px}
  .modal-meta{font-size:12px;color:var(--muted);margin-bottom:14px}
  .release-notes{background:#f7f9fc;border:1px solid var(--line);border-radius:8px;padding:12px 14px;white-space:pre-wrap;font-size:13px;line-height:1.7;max-height:300px;overflow:auto;color:#41556b}
  .modal-actions{display:flex;gap:10px;justify-content:flex-end;margin-top:16px;flex-wrap:wrap}
  .modal-card.disclaimer-card{width:min(760px,100%)}
  .disclaimer-body{font-size:13px;line-height:1.85;color:#334155;max-height:48vh;overflow:auto;padding-right:6px}
  .disclaimer-body p{margin:0 0 10px}
  .disclaimer-check{display:flex;gap:9px;align-items:flex-start;font-size:13px;margin-top:14px;cursor:pointer}
  .disclaimer-check input{width:17px;height:17px;margin-top:2px;accent-color:var(--blue)}
  .main{margin-left:222px;flex:1;min-width:0}
  .topbar{height:82px;background:#fff;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 28px;position:sticky;top:0;z-index:5}
  .crumb{font-size:11px;color:var(--muted);letter-spacing:.5px}
  .topbar h1{font-size:20px;margin:5px 0 0;font-weight:700}
  .top-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  .status-pill{display:inline-flex;align-items:center;gap:8px;background:#f7f9fc;border:1px solid var(--line);padding:8px 12px;border-radius:999px;font-size:13px;color:#44566a}
  .dot{width:9px;height:9px;border-radius:50%;background:#aab6c3}
  .dot.on{background:var(--green);box-shadow:0 0 0 4px rgba(22,163,106,.13)}
  .dot.err{background:var(--red);box-shadow:0 0 0 4px rgba(223,83,97,.12)}
  .btn{border:0;border-radius:9px;padding:10px 16px;font-size:13px;cursor:pointer;font-weight:600}
  .btn:disabled{opacity:.45;cursor:not-allowed}
  .btn.primary{background:var(--blue);color:#fff}
  .btn.primary:hover{background:var(--blue2)}
  .btn.danger{background:#fdeef0;color:#b52b3b;border:1px solid #f5cdd3}
  .btn.danger:hover{background:#fbdde1}
  .btn.ghost{background:#fff;color:#41556b;border:1px solid var(--line)}
  .btn.ghost:hover{border-color:#c8d5e5}
  .btn.link{background:transparent;color:var(--blue);padding:4px 6px;font-weight:500}
  .content{padding:22px 28px 34px;max-width:1280px}
  .page{display:none}
  .page.active{display:block;animation:fade .18s ease}
  @keyframes fade{from{opacity:.5;transform:translateY(2px)}to{opacity:1;transform:none}}
  .card{background:var(--card);border:1px solid var(--line);border-radius:13px;box-shadow:0 4px 18px rgba(31,45,61,.04);padding:18px 20px;margin-bottom:16px}
  .card-head{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:14px}
  .card-head h2{font-size:15px;margin:0;font-weight:700}
  .muted{color:var(--muted);font-size:12px}
  .hero{background:linear-gradient(120deg,#1e3c63,#2f6fed 58%,#4e8df7);color:#fff;border-radius:15px;padding:22px 24px;display:flex;align-items:center;justify-content:space-between;gap:20px;box-shadow:0 12px 28px rgba(47,111,237,.22);margin-bottom:16px}
  .hero-label{font-size:11px;letter-spacing:1.6px;color:#cfe0ff;text-transform:uppercase}
  .hero-status{font-size:28px;font-weight:800;margin-top:5px}
  .hero-sub{font-size:12px;color:#dbe8ff;margin-top:7px;max-width:560px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .hero-side{text-align:right;min-width:240px}
  .hero-progress-label{font-size:11px;color:#cfe0ff;letter-spacing:1px}
  .hero-progress{font-size:15px;font-weight:700;margin-top:6px}
  .metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:16px}
  .metric{background:#fff;border:1px solid var(--line);border-radius:13px;padding:16px 18px;box-shadow:0 4px 18px rgba(31,45,61,.04)}
  .metric-label{font-size:12px;color:var(--muted)}
  .metric-value{font-size:28px;font-weight:800;margin-top:8px;letter-spacing:.5px}
  .metric-foot{font-size:11px;color:var(--muted);margin-top:3px}
  .two-col{display:grid;grid-template-columns:1.1fr 1fr;gap:16px}
  .quick{display:grid;grid-template-columns:1fr 1fr;gap:10px}
  .quick button{justify-content:center}
  .log{border-radius:9px;background:var(--log);color:#c8d7e6;padding:12px 14px;font-family:Consolas,"Cascadia Mono",monospace;font-size:12px;line-height:1.6;white-space:pre-wrap;word-break:break-word;overflow:auto;margin:0}
  .log.mini{height:218px}
  .log.full{height:calc(100vh - 260px);min-height:360px}
  .form-grid{display:grid;grid-template-columns:repeat(3,minmax(180px,1fr));gap:14px}
  .field label{display:block;font-size:12px;color:var(--muted);margin-bottom:6px}
  .field input{width:100%;border:1px solid var(--line);border-radius:8px;padding:10px 11px;font-size:14px;color:var(--text);outline:none;background:#fbfcfe}
  .field input:focus{border-color:var(--blue);box-shadow:0 0 0 3px rgba(47,111,237,.1)}
  .hint{font-size:11px;color:var(--muted);margin-top:5px}
  .combo-groups{display:flex;flex-direction:column;gap:24px;padding-bottom:8px}
  .combo-group{padding:2px 0 4px}
  .combo-group h3{font-size:14px;margin:0 0 12px;padding-bottom:9px;border-bottom:1px solid var(--line);color:#425466;display:flex;align-items:center;gap:8px}
  .combo-group h3 .count{font-weight:400;color:var(--muted);font-size:12px}
  .combo-group h3 .group-actions{margin-left:auto;font-size:11px;font-weight:400;color:var(--blue);cursor:pointer;white-space:nowrap}
  .combo-subgroup{margin-top:12px}
  .combo-subgroup h4{font-size:12px;margin:0 0 10px;padding:8px 10px;border-radius:8px;background:#f7f9fc;color:#6b7c93;display:flex;align-items:center;gap:8px}
  .combo-subgroup h4 .count{font-weight:400;color:var(--muted);font-size:11px}
  .combo-subgroup h4 .group-actions{margin-left:auto;font-size:11px;font-weight:400;color:var(--blue);cursor:pointer;white-space:nowrap}
  .combo-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;align-items:stretch}
  .combo-card{display:flex;align-items:center;gap:10px;min-height:48px;border:1px solid var(--line);border-radius:10px;padding:12px 14px;background:#fbfcfe;cursor:pointer}
  .combo-card:has(input:checked){border-color:#b9d0f5;background:#f3f8ff}
  .combo-card input{width:17px;height:17px;accent-color:var(--blue)}
  .combo-card .name{font-weight:600;font-size:14px;line-height:1.35;overflow-wrap:anywhere}
  .combo-card .tag{font-size:11px;color:var(--muted);margin-left:auto}
  .mode-row{display:flex;gap:18px;flex-wrap:wrap;margin-bottom:16px}
  .mode-row label{display:flex;align-items:center;gap:7px;font-size:14px}
  .mode-row input{accent-color:var(--blue)}
  .actions{display:flex;gap:10px;flex-wrap:wrap}
  .log-head-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:12px;color:var(--muted)}
  .help-list{line-height:1.9;font-size:14px;padding-left:20px;margin:0}
  .help-list code{background:#f0f4fa;border:1px solid var(--line);border-radius:5px;padding:1px 5px;font-family:Consolas,monospace;font-size:12px}
  .notice{border-left:3px solid var(--gold);background:#fff9e9;padding:11px 14px;border-radius:6px;color:#745716;font-size:13px;line-height:1.7}
  .overview-grid{display:grid;grid-template-columns:520px minmax(0,1fr);gap:16px;height:calc(100vh - 132px);min-height:520px}
  .panel{background:#fff;border:1px solid var(--line);border-radius:12px;box-shadow:0 4px 18px rgba(31,45,61,.04);display:flex;flex-direction:column;min-height:0;overflow:hidden}
  .panel-head{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:14px 16px;border-bottom:1px solid var(--line);background:#fff}
  .panel-head h2{font-size:16px;margin:2px 0 0;font-weight:700}
  .panel-eyebrow{font-size:9px;letter-spacing:1.5px;color:var(--muted);font-weight:700}
  .panel-body{padding:12px;overflow:auto;min-height:0}
  .scheduler-state{font-size:11px;color:#5d6f83;background:#f3f6fa;border:1px solid var(--line);border-radius:999px;padding:5px 10px}
  .task-group-label{font-size:10px;letter-spacing:1.2px;color:var(--muted);font-weight:700;margin:4px 2px 8px}
  .task-item{border:1px solid var(--line);border-radius:10px;background:#fbfcfe;padding:12px;margin-bottom:10px}
  .sched-board{display:flex;flex-direction:column;gap:10px;margin-bottom:14px}
  .sched-col{background:#f7f9fc;border:1px solid var(--line);border-radius:9px;padding:9px 10px;min-height:56px}
  .sched-col h3{font-size:10px;letter-spacing:1.2px;color:var(--muted);margin:0 0 7px;font-weight:800;text-transform:uppercase}
  .sched-task{background:#fff;border:1px solid #e7edf5;border-radius:7px;padding:8px 10px;margin-bottom:6px;font-size:11px;display:flex;align-items:center;justify-content:space-between;gap:10px;min-width:0}
  .sched-task strong{font-size:12px;color:var(--text);font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1;min-width:0}
  .sched-task span{color:var(--muted);font-size:10px;white-space:nowrap;flex:none}
  .sched-empty{font-size:11px;color:#9aa8b7;padding:7px 2px}
  .sched-running{border-color:#b9d0f5;background:#f2f8ff}
  .sched-badge{font-size:9px;border-radius:999px;padding:2px 6px;background:#eef3fa;color:#60738a;flex:none}
  .sched-badge.on{background:#e8f7ef;color:#228765}
  .task-panel .form-grid{grid-template-columns:1fr}
  @media(max-width:720px){.sched-board{display:flex}}
  .task-item.running{border-color:#b9d0f5;background:#f3f8ff;box-shadow:inset 3px 0 0 var(--blue)}
  .task-top{display:flex;align-items:center;gap:10px}
  .task-icon{width:32px;height:32px;border-radius:8px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px;flex:none}
  .task-icon.blue{background:#e8f1ff;color:#2f6fed}
  .task-icon.purple{background:#f0e9ff;color:#6b4bd6}
  .task-icon.green{background:#e7f8f1;color:#228765}
  .task-main{min-width:0;flex:1}
  .task-name{font-size:14px;font-weight:700;line-height:1.3}
  .task-desc{font-size:11px;color:var(--muted);margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .task-badge{font-size:10px;color:#7b8a9a;background:#eef2f7;border-radius:999px;padding:4px 8px;white-space:nowrap}
  .task-badge.running{color:#0e7a4f;background:#e7f7ef}
  .task-progress{font-size:11px;color:#637487;margin:9px 0 8px;min-height:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .task-actions{display:flex;gap:7px}
  .btn.mini{padding:6px 10px;font-size:11px;border-radius:7px}
  .info-rows{border-top:1px solid var(--line);padding-top:8px}
  .info-row{display:flex;align-items:center;justify-content:space-between;font-size:12px;color:var(--muted);padding:6px 2px}
  .info-row strong{font-size:12px;color:var(--text);font-weight:600}
  .overview-log{flex:1;height:auto;min-height:0;border-radius:0;font-size:12px;line-height:1.75;padding:14px 16px}
  .log-tools{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
  .adb-current{display:flex;gap:8px;align-items:center}
  .adb-current input{flex:1;min-width:0;border:1px solid var(--line);border-radius:8px;padding:11px 12px;background:#fbfcfe;font-family:Consolas,"Cascadia Mono",monospace;font-size:14px;color:var(--text);outline:none}
  .adb-current input:focus{border-color:var(--blue)}
  .adb-list{display:flex;flex-direction:column;gap:9px}
  .adb-item{display:flex;align-items:center;gap:12px;border:1px solid var(--line);border-radius:10px;padding:12px 14px;background:#fbfcfe}
  .adb-item.selected{border-color:#9fc0f7;background:#f3f8ff;box-shadow:inset 3px 0 0 var(--blue)}
  .adb-item.offline{opacity:.65}
  .adb-radio{width:16px;height:16px;accent-color:var(--blue);flex:none}
  .adb-meta{min-width:0;flex:1}
  .adb-name{font-size:13px;font-weight:700}
  .adb-serial{font-family:Consolas,"Cascadia Mono",monospace;font-size:12px;color:#41556b;margin-top:3px}
  .adb-sub{font-size:10px;color:var(--muted);margin-top:3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .adb-badge{font-size:10px;border-radius:999px;padding:3px 7px;margin-left:6px;background:#eef2f7;color:#7b8a9a}
  .adb-badge.game{background:#e7f7ef;color:#0e7a4f}
  .adb-badge.online{background:#e8f1ff;color:#2f6fed}
  .adb-actions{display:flex;gap:6px;flex:none}
  .empty{color:var(--muted);font-size:12px;padding:12px;text-align:center;border:1px dashed var(--line);border-radius:9px}
  .toast{position:fixed;right:24px;bottom:24px;background:#1f3042;color:#eef6ff;padding:12px 16px;border-radius:9px;font-size:13px;box-shadow:0 12px 32px rgba(0,0,0,.25);display:none;z-index:20;max-width:420px}
  .toast.show{display:block}
  @media(max-width:1400px){
    .combo-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
  }
  @media(max-width:1000px){
    .sidebar{width:190px}.main{margin-left:190px}.metrics{grid-template-columns:repeat(2,1fr)}
    .two-col{grid-template-columns:1fr}.form-grid{grid-template-columns:repeat(2,1fr)}.combo-grid{grid-template-columns:repeat(2,1fr)}
    .overview-grid{grid-template-columns:1fr;height:auto}.panel{min-height:420px}.overview-log{min-height:320px}
  }
  @media(max-width:720px){
    .app{display:block}.sidebar{position:static;width:auto;inset:auto}.brand{padding:14px 16px}
    nav{display:flex;overflow:auto;padding:8px}.nav-item{margin:0 4px 0 0;white-space:nowrap;width:auto}.side-bottom{display:none}
    .main{margin-left:0}.topbar{height:auto;padding:14px 16px;align-items:flex-start;gap:10px;flex-wrap:wrap}
    .content{padding:14px}.metrics,.form-grid,.combo-grid{grid-template-columns:1fr}.hero{display:block}.hero-side{text-align:left;margin-top:14px}
  }

  /* ALAS light theme: assets/gui/css/light-alas.css + alas.css layout */
  :root{
    --alas-accent:#4e4c97;--alas-bg:#f9f9f9;--alas-line:#d0d0d0;
    --alas-text:#2c2c2c;--alas-muted:#777777;--alas-purple:#7a77bb;
  }
  body{background:var(--alas-bg);color:var(--alas-text)}
  .sidebar{
    width:16rem!important;background:#fff!important;color:var(--alas-text)!important;
    border-right:1px solid var(--alas-line)!important;
    box-shadow:0 0 8px rgba(0,0,0,.1)!important;
  }
  .main{margin-left:16rem!important}
  .brand{padding:1rem .75rem .75rem!important;border-bottom:0!important;gap:.6rem}
  .brand-name{font-size:1.15rem!important;color:var(--alas-text)!important;letter-spacing:0!important}
  .brand-sub{font-size:.6rem!important;color:var(--alas-muted)!important;letter-spacing:.08em!important}
  .brand-mark{width:42px!important;height:42px!important;box-shadow:none!important}
  nav{padding:.5rem .5rem!important}
  .nav-item{
    background:transparent!important;color:var(--alas-text)!important;
    border-radius:0!important;border-left:3px solid transparent!important;
    padding:.38rem .75rem!important;margin-bottom:.06rem!important;
    font-size:.875rem!important;font-weight:400!important;box-shadow:none!important;
  }
  .nav-item:hover{background:#f4f3fb!important;color:var(--alas-accent)!important;border-left-color:var(--alas-purple)!important}
  .nav-item.active{
    background:transparent!important;color:var(--alas-accent)!important;
    border-left-color:var(--alas-accent)!important;font-weight:700!important;
    padding-right:.625rem!important;box-shadow:none!important;
  }
  .nav-item .ico{width:1.25rem!important;color:inherit!important}
  .side-bottom{border-top:1px solid var(--alas-line)!important;padding:.75rem!important}
  .side-version{color:var(--alas-muted)!important}
  .side-update,.side-close{
    background:#fff!important;color:var(--alas-text)!important;
    border:1px solid var(--alas-line)!important;border-radius:0!important;
  }
  .side-update:hover,.side-close:hover{background:#f4f3fb!important;color:var(--alas-accent)!important}
  .topbar{
    height:4rem!important;background:#fff!important;border-bottom:0!important;
    box-shadow:0 0 8px rgba(0,0,0,.2)!important;padding:0 .75rem!important;
  }
  .crumb{font-size:.7rem!important;color:var(--alas-muted)!important}
  .topbar h1{font-size:1.2rem!important;margin:.1rem 0 0!important;font-weight:600!important}
  .status-pill{
    border-radius:0!important;background:#fff!important;border:1px solid var(--alas-line)!important;
    padding:.35rem .6rem!important;color:var(--alas-text)!important;
  }
  .btn{
    border-radius:0!important;font-weight:400!important;
    background:#fff;color:var(--alas-text);border:1px solid var(--alas-line);
    padding:.42rem .75rem!important;
  }
  .btn.primary{background:var(--alas-accent)!important;border-color:var(--alas-accent)!important;color:#fff!important}
  .btn.primary:hover{background:#3f3d82!important}
  .btn.danger{background:#fff!important;color:#b52b3b!important;border-color:#e3b7bd!important}
  .btn.ghost{background:#fff!important;color:var(--alas-text)!important;border-color:var(--alas-line)!important}
  .btn.ghost:hover{border-color:var(--alas-accent)!important;color:var(--alas-accent)!important}
  .btn.link{color:var(--alas-accent)!important}
  .app{min-height:calc(100vh - 4rem)}
  .content{padding:.625rem!important;max-width:none!important;background:var(--alas-bg)}
  .page.active{animation:none}
  .card,.panel,.metric{
    border:1px solid var(--alas-line)!important;border-radius:0!important;
    box-shadow:none!important;background:#fff!important;
  }
  .card{padding:1rem!important;margin-bottom:.625rem!important}
  .card-head h2,.panel-head h2{font-size:1.05rem!important;font-weight:600!important}
  .panel-head{padding:.6rem .75rem!important;border-bottom:1px solid var(--alas-line)!important}
  .panel-eyebrow{display:none!important}
  .muted,.hint{color:var(--alas-muted)!important}
  .hero{
    background:#fff!important;color:var(--alas-text)!important;box-shadow:none!important;
    border:1px solid var(--alas-line)!important;border-radius:0!important;
  }
  .hero-label,.hero-sub,.hero-progress-label{color:var(--alas-muted)!important}
  .hero-status{color:var(--alas-text)!important;font-size:1.5rem!important;font-weight:600!important}
  .hero-progress{color:var(--alas-accent)!important}
  .overview-grid{
    grid-template-columns:minmax(16rem,20rem) minmax(24rem,1fr)!important;
    gap:.625rem!important;height:calc(100vh - 5.25rem)!important;
  }
  .sched-col,.task-item,.combo-card,.adb-item,.sched-task{
    border-radius:0!important;background:#fff!important;border-color:var(--alas-line)!important;
  }
  .sched-col{background:#fff!important;padding:.6rem!important}
  .sched-task{padding:.35rem .5rem!important}
  .log{
    background:#fff!important;color:#616161!important;border:1px solid var(--alas-line)!important;
    border-radius:0!important;font-family:Menlo,Consolas,"DejaVu Sans Mono","Courier New",monospace!important;
    font-size:.85rem!important;line-height:1.2!important;
  }
  .overview-log{border:0!important;border-top:1px solid var(--alas-line)!important}
  .field label{color:var(--alas-muted)!important;font-size:.8rem!important}
  .field input,.adb-current input{
    background:transparent!important;border:0!important;border-bottom:2px solid var(--alas-accent)!important;
    border-radius:0!important;padding:.35rem .5rem!important;color:var(--alas-text)!important;
  }
  .field input:focus,.adb-current input:focus{box-shadow:none!important;background:#fff!important}
  .notice{
    border-left:0!important;background:#f4f3fb!important;color:var(--alas-text)!important;
    border-radius:0!important;padding:.6rem .75rem!important;
  }
  .combo-subgroup h4{background:#f4f3fb!important;border-radius:0!important;color:var(--alas-text)!important}
  .modal-card{border-radius:0!important;box-shadow:0 0 12px rgba(0,0,0,.25)!important}
  .modal-meta{color:var(--alas-muted)!important}
  .scheduler-state,.task-badge,.sched-badge,.adb-badge{border-radius:0!important}
  @media(max-width:1000px){
    .sidebar{width:15rem!important}.main{margin-left:15rem!important}
    .overview-grid{grid-template-columns:1fr!important;height:auto!important}
  }
  @media(max-width:720px){
    .sidebar{width:auto!important}.main{margin-left:0!important}
  }

  /* ALAS shell: full-width header, 4rem rail, 12rem menu */
  .alas-header{
    display:grid!important;grid-template-columns:4.4rem auto auto minmax(0,1fr) auto!important;
    align-items:center!important;column-gap:.5rem!important;
    position:sticky!important;top:0!important;z-index:100!important;
    height:4rem!important;padding:0 .75rem!important;
  }
  .alas-idle{display:flex;align-items:center;gap:.4rem;font-size:1.1rem;color:var(--alas-text);white-space:nowrap}
  .alas-idle .dot{width:.9rem;height:.9rem;border:2px solid #777;background:transparent;box-shadow:none}
  .alas-header .top-actions{display:none!important}
  .alas-header .topbar-title{
    position:absolute!important;left:50%!important;top:50%!important;
    transform:translate(-50%,-50%)!important;width:40%!important;
    text-align:center!important;pointer-events:none;
  }
  .alas-header .topbar-title h1{font-size:1.35rem!important;font-weight:500!important;margin:0!important}
  .menu-group{border:0!important;padding:0!important;margin:.15rem 0!important}
  .menu-group>summary{
    list-style:none!important;cursor:pointer;padding:.35rem .75rem!important;
    font-size:.9rem!important;font-weight:600!important;color:var(--alas-text)!important;
    display:flex!important;align-items:center;gap:.35rem;
  }
  .menu-group>summary::-webkit-details-marker{display:none}
  .menu-group>summary:before{content:"▶";font-size:.6rem;transition:transform .12s}
  .menu-group[open]>summary:before{transform:rotate(90deg)}
  .menu-group .nav-item{padding-left:1.55rem!important;font-weight:400!important}
  .menu-group:has(.nav-item.active)>summary{color:var(--alas-accent)!important}
  .alas-header{-webkit-app-region:drag}
  .window-controls{display:none;align-items:center;gap:.15rem;margin-left:auto;-webkit-app-region:no-drag}
  body.electron .window-controls{display:flex}
  .win-btn{
    width:2.2rem;height:2rem;border:0;background:transparent;color:#444;
    font-size:1rem;line-height:1;cursor:pointer;border-radius:0;
  }
  .win-btn:hover{background:#ececec}
  .win-btn.close:hover{background:#d9363e;color:#fff}
  .alas-header button,.alas-header summary{-webkit-app-region:no-drag}
  .alas-header .brand-mark{margin:auto!important}
  .alas-header .brand-name{
    font-size:1.15rem!important;font-weight:700!important;margin:auto 0!important;
    white-space:nowrap!important;
  }
  .topbar-title{min-width:0}
  .topbar-title .crumb{margin:0}
  .topbar-title h1{margin:.1rem 0 0!important;font-size:1.2rem!important;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .alas-header .top-actions{justify-content:flex-end}
  .alas-rail{
    position:fixed;left:0;top:4rem;bottom:0;width:4.5rem;z-index:92;
    display:flex;flex-direction:column;align-items:center;gap:.35rem;
    padding:.75rem .125rem;background:#fff;border-right:1px solid var(--alas-line);
  }
  .rail-instances{display:flex;flex-direction:column;align-items:center;gap:.35rem;width:100%}
  .rail-empty{width:3.2rem;text-align:center;font-size:.65rem;color:#9aa8b7;padding:.45rem 0}
  .rail-spacer{flex:1;min-height:.25rem}
  .rail-item,.rail-instance{
    width:3.2rem;height:3.9rem;border:0;border-left:3px solid transparent;background:transparent;
    color:var(--alas-text);font-size:.7rem;cursor:pointer;border-radius:0;
    display:flex;flex-direction:column;align-items:center;justify-content:center;gap:.2rem;
  }
  .rail-instance.offline{opacity:.45}
  .rail-plus{width:2rem;height:2rem;display:flex;align-items:center;justify-content:center;border:1px solid #b8c3ce;color:#5d6f83;font-size:1.5rem;line-height:1}
  .rail-icon{width:2rem;height:2rem;object-fit:contain;display:block}
  .rail-item:hover,.rail-item.active,.rail-instance:hover,.rail-instance.active{color:var(--alas-accent);border-left-color:var(--alas-accent);background:#f4f3fb}
  .rail-item span,.rail-instance span{line-height:1}
  .sidebar{
    left:4.5rem!important;top:4rem!important;bottom:0!important;width:11.5rem!important;
    z-index:91!important;padding-top:.75rem!important;
  }
  .sidebar .brand{display:none!important}
  .main{margin-left:16rem!important}
  .content{min-height:calc(100vh - 4rem)}
  @media(max-width:1000px){
    .alas-header{grid-template-columns:3.6rem minmax(0,1fr) auto!important}
    .alas-header .brand-name{font-size:1rem!important}
  }
  @media(max-width:720px){
    .alas-header{height:auto!important;min-height:4rem;grid-template-columns:3rem minmax(0,1fr)!important;row-gap:.25rem}
    .alas-header .top-actions{grid-column:1/-1;justify-content:flex-start}
    .alas-rail{display:none!important}
    .sidebar{position:static!important;width:auto!important;border-right:0!important;box-shadow:none!important;padding-top:.25rem!important}
    .sidebar nav{display:flex;overflow:auto}
    .main{margin-left:0!important}
  }

  /* Overview: ALAS scheduler three-section column */
  .overview-grid>.task-panel{align-self:start}
  .task-panel .panel-head{padding:.6rem .75rem!important;min-height:3rem}
  .task-panel .panel-head h2{font-size:1.25rem!important;margin:0!important}
  .task-panel .panel-body{padding:.3125rem!important;overflow:hidden!important}
  .task-panel .sched-board{
    height:100%!important;display:flex!important;flex-direction:column!important;
    gap:.3125rem!important;margin:0!important;
  }
  .task-panel .sched-col{
    margin:0!important;padding:.625rem!important;min-height:0!important;
    display:grid!important;grid-template-rows:auto auto 1fr!important;
  }
  .task-panel .sched-col:nth-child(1),
  .task-panel .sched-col:nth-child(2),
  .task-panel .sched-col:nth-child(3){flex:0 0 auto}
  .task-panel .sched-col h3{
    font-size:1.25rem!important;font-weight:500!important;letter-spacing:0!important;
    text-transform:none!important;color:var(--alas-text)!important;margin:0 .625rem .35rem!important;
  }
  .task-panel .sched-col h3:after{
    content:"";display:block;border-top:1px solid var(--alas-line);margin-top:.35rem;
  }
  .task-panel #schedRunning,
  .task-panel #schedQueue,
  .task-panel #schedWaiting{overflow:visible!important;min-height:0}
  .task-panel .sched-task{
    display:grid!important;grid-template-columns:minmax(0,1fr) auto!important;
    align-items:center!important;gap:.35rem!important;
    font-size:.875rem!important;padding:.25rem .375rem!important;
  }
  .task-panel .sched-task-main{min-width:0;display:flex;flex-direction:column;gap:.1rem}
  .task-panel .sched-task-main strong{font-size:.9rem!important;font-weight:500!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .task-panel .sched-task-main small{font-size:.72rem!important;color:var(--alas-muted)!important}
  .task-panel .sched-settings{padding:.1rem .4rem!important;font-size:.7rem!important;min-width:auto!important}
  .task-panel .sched-empty{font-size:.875rem!important;text-align:center;color:#a9a9a9!important;padding:.4rem!important}
  .task-panel .task-group-label,
  .task-panel .task-item,
  .task-panel .info-rows{display:none!important}
  .log-panel .panel-head{padding:.6rem .75rem!important;min-height:3rem}
  .log-panel .panel-head h2{font-size:1.25rem!important;margin:0!important}
  .log-panel .log-tools .btn:not(#scrollBtn){display:none!important}
  .log-panel .log-tools input{display:none!important}
  .log-panel .overview-log{padding:1rem!important}
  #logFilter{display:none!important}
  /* ALAS task pages: no marketing hero, title lives in the header */
  #page-exchange>.hero,
  #page-challenge>.hero,
  #page-soul>.hero,
  #page-wending>.hero,
  #page-daixing>.hero,
  #page-month>.hero{display:none!important}
  #schedulerModal .task-item{display:block!important;padding:0!important;border:0!important}
  #schedulerModal .task-group-label{display:none!important}
  #schedulerModal .form-grid{grid-template-columns:1fr 1fr!important;gap:1rem!important}
  #page-exchange .metrics,
  #page-challenge .metrics,
  #page-soul .metrics,
  #page-wending .metrics,
  #page-daily .metrics{margin-bottom:.625rem!important}
  .field .check-line{
    display:flex!important;align-items:center;gap:.45rem;
    margin:0 0 .35rem!important;font-size:.85rem!important;line-height:1.45;
    color:var(--text)!important;cursor:pointer;
  }
  .field .check-line input[type="checkbox"],
  .field .check-line input[type="radio"]{
    width:1rem!important;height:1rem!important;margin:0!important;padding:0!important;
    border:0!important;border-radius:0!important;flex:0 0 auto;accent-color:var(--alas-accent);
  }
</style>
</head>
<body>
<header class="topbar alas-header">
  <img class="brand-mark" src="/icon.png?v=1" alt="秦时明月小助手">
  <div class="brand-name">秦时明月</div>
  <div class="alas-idle"><span id="dot" class="dot"></span><span id="status">空闲</span></div>
  <div class="topbar-title">
    <div class="crumb" style="display:none">秦时明月小助手 / <span id="crumbPage">总览</span></div>
    <h1 id="pageTitle">运行总览</h1>
  </div>
  <div class="top-actions"></div>
  <div class="window-controls">
    <button class="win-btn" onclick="window.desktopWindow && window.desktopWindow.minimize()" title="最小化">—</button>
    <button class="win-btn" onclick="window.desktopWindow && window.desktopWindow.toggleMaximize()" title="最大化">□</button>
    <button class="win-btn close" onclick="window.desktopWindow && window.desktopWindow.close()" title="关闭">×</button>
  </div>
</header>
<div class="app">
  <aside class="alas-rail" aria-label="模拟器实例">
    <div id="railInstances" class="rail-instances"><div class="rail-empty">识别中…</div></div>
    <button class="rail-item" onclick="refreshAdbInstances()" title="重新识别模拟器实例">
      <span class="rail-plus">+</span><span>刷新</span>
    </button>
    <div class="rail-spacer"></div>
    <button class="rail-item" data-page="adb" data-title="设备连接" title="设备连接">
      <img class="rail-icon" src="/gui/icon/setting.svg" alt=""><span>设备</span>
    </button>
  </aside>
  <aside class="sidebar">
    <nav>
      <button class="nav-item active" data-page="overview" data-title="运行总览">总览</button>

      <details class="menu-group" open>
        <summary>兑换</summary>
        <button class="nav-item" data-page="settings" data-title="禁地兑换">禁地兑换</button>
        <button class="nav-item" data-page="exchange" data-title="魂魄兑换">魂魄兑换</button>
      </details>

      <details class="menu-group" open>
        <summary>每日挑战</summary>
        <button class="nav-item" data-page="soul" data-title="魂道挑战">魂道挑战</button>
        <button class="nav-item" data-page="wending" data-title="问鼎挑战">问鼎挑战</button>
      </details>

      <details class="menu-group">
        <summary>每日奖励</summary>
        <button class="nav-item" data-page="daixing" data-title="代行司">代行司</button>
        <button class="nav-item" data-page="month" data-title="每日月卡">每日月卡</button>
      </details>

      <details class="menu-group">
        <summary>系统</summary>
        <button class="nav-item" data-page="adb" data-title="设备连接">设备连接</button>
        <button class="nav-item" data-page="logs" data-title="运行日志">运行日志</button>
        <button class="nav-item" data-page="help" data-title="使用帮助">使用帮助</button>
      </details>
    </nav>
    <div class="side-bottom">
      <div class="side-version">v1.6.1 · 本地小助手</div>
      <button class="side-update" onclick="checkUpdate()">检查更新</button>
      <button class="side-close" onclick="shutdownPanel()">关闭小助手</button>
    </div>
  </aside>

  <main class="main">
    <div class="content">
      <section id="page-overview" class="page active">
        <div class="overview-grid">
          <div class="panel task-panel">
            <div class="panel-head">
              <div>
                <div class="panel-eyebrow">SCHEDULER</div>
                <h2>调度器</h2>
              </div>
              <div style="display:flex;gap:8px;align-items:center">
                <span class="scheduler-state" id="schedulerState">空闲</span>
                <button class="btn ghost mini" onclick="openSchedulerSettings()">设置</button>
                <button id="btnStart" class="btn primary mini task-start" onclick="startCurrentTask()">开始</button>
                <button id="btnStop" class="btn danger mini task-stop" onclick="stopBot()" disabled>停止</button>
              </div>
            </div>
            <div class="panel-body">
              <div class="sched-board">
                <div class="sched-col">
                  <h3>运行中</h3>
                  <div id="schedRunning"><div class="sched-empty">空闲</div></div>
                </div>
                <div class="sched-col">
                  <h3>队列中</h3>
                  <div id="schedQueue"><div class="sched-empty">未选择任务</div></div>
                </div>
                <div class="sched-col">
                  <h3>等待中</h3>
                  <div id="schedWaiting"><div class="sched-empty">—</div></div>
                </div>
              </div>

              <div class="task-group-label">任务</div>

              <div class="task-item" id="taskTreasure">
                <div class="task-top">
                  <div class="task-icon blue">禁</div>
                  <div class="task-main">
                    <div class="task-name">禁地兑换</div>
                    <div class="task-desc">顶部材料 → 底部元宝</div>
                  </div>
                  <span class="task-badge" id="taskTreasureStatus">待运行</span>
                </div>
                <div class="task-progress" id="taskTreasureProgress">等待开始</div>
                <div class="task-actions">
                  <button id="taskTreasureStart" class="btn primary mini task-start" onclick="startBot()">开始</button>
                  <button class="btn ghost mini" onclick="switchPageByName('settings')">设置</button>
                </div>
              </div>

              <div class="task-group-label" style="margin-top:18px">统一调度设置</div>
              <div class="task-item" id="taskSchedulerSettings">
                <div class="form-grid">
                  <div class="field">
                    <label>加入调度（勾选后保存）</label>
                    <label class="check-line"><input id="schedTreasure" type="checkbox" checked> 禁地兑换</label>
                    <label class="check-line"><input id="schedSoul" type="checkbox" checked> 魂道挑战</label>
                    <label class="check-line"><input id="schedWending" type="checkbox" checked> 问鼎挑战</label>
                    <label class="check-line"><input id="schedDaixing" type="checkbox" checked> 代行司</label>
                    <label class="check-line"><input id="schedMonth" type="checkbox" checked> 每日月卡</label>
                    <label class="check-line"><input id="schedHunpo" type="checkbox" checked> 魂魄兑换</label>
                  </div>
                  <div class="field">
                    <label>调度循环</label>
                    <label class="check-line"><input id="schedLoop" type="checkbox"> 持续循环</label>
                    <label class="check-line"><input id="notifyDone" type="checkbox" onchange="enableNotifications()"> 完成后桌面通知</label>
                    <label>循环间隔（秒）</label>
                    <input id="schedInterval" type="number" min="5" step="5" value="30">
                  </div>
                </div>
              </div>

              <div class="task-group-label" style="margin-top:18px">运行信息</div>
              <div class="info-rows">
                <div class="info-row"><span>运行状态</span><strong id="overviewStatus">空闲</strong></div>
                <div class="info-row"><span>当前任务</span><strong id="overviewTask">—</strong></div>
                <div class="info-row"><span>运行时长</span><strong id="overviewElapsed">00:00:00</strong></div>
                <div class="info-row"><span>已兑换</span><strong id="overviewExchanges">0</strong></div>
                <div class="info-row"><span>已挑战</span><strong id="overviewChallenges">0</strong></div>
                <div class="info-row"><span>当前贡献</span><strong id="overviewContribution">—</strong></div>
              </div>
            </div>
          </div>

          <div class="panel log-panel">
            <div class="panel-head">
              <div>
                <div class="panel-eyebrow">LIVE LOG</div>
                <h2>运行日志</h2>
              </div>
              <div class="log-tools">
                <input id="logFilter" placeholder="筛选日志…" oninput="applyLogFilter()" style="width:120px;padding:5px 8px;border:1px solid var(--line);border-radius:7px;font-size:11px">
                <button class="btn ghost mini" id="scrollBtn" onclick="toggleLogScroll()">自动滚动：开</button>
                <button class="btn ghost mini" onclick="openLogs()">日志目录</button>
                <button class="btn ghost mini" onclick="openFailures()">失败现场</button>
                <button class="btn ghost mini" onclick="clearLog()">清空</button>
              </div>
            </div>
            <pre id="overviewLog" class="log overview-log">控制台已启动。
请选择左侧任务开始，或先到“设备连接”确认 ADB 地址。</pre>
          </div>
        </div>
      </section>

      <section id="page-adb" class="page">
        <div class="card">
          <div class="card-head">
            <div>
              <div class="panel-eyebrow">DEVICE</div>
              <h2>模拟器 ADB 地址</h2>
            </div>
            <button class="btn primary" onclick="scanAdb()">重新识别</button>
          </div>
          <div class="adb-current">
            <input id="adbCurrent" type="text" placeholder="例如 127.0.0.1:16384，可手动输入" onchange="applyManualAdb()">
            <button class="btn primary" onclick="applyManualAdb()">应用</button>
            <button class="btn ghost" onclick="copyAdbField()">复制</button>
            <button class="btn ghost" onclick="selectAdbField()">全选</button>
            <button class="btn ghost" onclick="testDevice()">自检</button>
          </div>
          <div class="hint" id="deviceTestResult" style="margin-top:8px"></div>
          <div class="hint" id="adbScanHint">正在扫描 MuMu 实例和 ADB 设备…</div>
        </div>

        <div class="card">
          <div class="card-head"><h2>识别结果</h2><span class="muted">选中后点“使用”，地址会写入当前 ADB 设置</span></div>
          <div id="adbList" class="adb-list">
            <div class="empty">尚未识别</div>
          </div>
        </div>
      </section>

      <section id="page-exchange" class="page">
        <div class="card">
          <div class="card-head"><h2>魂魄兑换</h2><span class="muted">灵元兑换</span></div>
          <div class="notice">
            不再按具体魂魄名和次数兑换；勾选需要兑换的魂魄颜色，使用当前灵元兑换并刷新。灵元不足时停止，不强制十连。
          </div>
          <div class="form-grid" style="margin-top:14px">
            <div class="field">
              <label>兑换颜色</label>
              <label class="check-line"><input id="hunpoColorOrange" type="checkbox" checked> 橙色魂魄</label>
              <label class="check-line"><input id="hunpoColorPurple" type="checkbox" checked> 紫色魂魄</label>
              <label class="check-line"><input id="hunpoColorBlue" type="checkbox" checked> 蓝色魂魄</label>
            </div>
            <div class="field">
              <label for="hunpoDrawBatches">十次万众瞩目抽数（可选）</label>
              <input id="hunpoDrawBatches" type="number" min="0" step="1" value="0">
              <div class="hint">0 = 不抽，直接用现有灵元；大于 0 才在兑换前按该次数十连</div>
            </div>
          </div>
          <div class="actions" style="margin-top:14px">
            <button class="btn primary task-start" onclick="startHunpo()">开始魂魄兑换</button>
            <button class="btn danger task-stop" onclick="stopBot()">停止</button>
          </div>
        </div>
      </section>

      <section id="page-settings" class="page">
        <div class="card">
          <div class="card-head"><h2>禁地兑换参数</h2><span class="muted">参数会通过命令行传给运行脚本</span></div>
          <div class="form-grid">
            <div class="field"><label>兑换次数</label><input id="max_exchanges" type="number" min="0" step="1"><div class="hint">0 = 不限次数</div></div>
            <div class="field"><label>刷新次数</label><input id="max_refreshes" type="number" min="0" step="1"><div class="hint">0 = 不限次数</div></div>
            <div class="field"><label>最长运行（分钟）</label><input id="max_runtime_minutes" type="number" min="0" step="1"><div class="hint">0 = 不限时间</div></div>
            <div class="field"><label>目标贡献值</label><input id="target_contribution" type="number" min="0" step="1"><div class="hint">0 = 不启用；达到后自动停止</div></div>
            <div class="field"><label>贡献检查间隔（次）</label><input id="contribution_check_interval" type="number" min="1" step="1"><div class="hint">默认每 10 次兑换/刷新操作检查一次贡献值</div></div>
            <div class="field"><label>接近目标阈值</label><input id="contribution_near_target" type="number" min="0" step="50"><div class="hint">差值 ≤ 阈值时自动改为每 1 次检查，默认 500</div></div>
            <div class="field"><label>连续异常停止</label><input id="max_exchange_failures" type="number" min="0" step="1"><div class="hint">0 = 失败时只跳过本列，刷新后继续尝试</div></div>
            <div class="field"><label>点击按压（ms）</label><input id="click_ms" type="number" min="40" step="10"><div class="hint">80 较快；点不动改 100~120</div></div>
            <div class="field"><label>快速模式</label><label class="check-line"><input id="fastMode" type="checkbox"> 缩短确认/刷新等待</label><div class="hint">约快 1.5～2.5 倍；若偶尔点空可关闭</div></div>
            <div class="field"><label>ADB 地址</label><input id="serial" type="text"><div class="hint">如 127.0.0.1:16416</div></div>
          </div>
        </div>

        <div class="card">
          <div class="card-head"><h2>兑换组合</h2><span class="muted">按「上方道具 → 下方目标」逐项开关；失败只跳过本列，刷新后继续尝试</span></div>
          <div id="combos" class="combo-groups"></div>
        </div>

        <div class="card">
          <div class="card-head"><h2>按顶部花纹颜色兑换元宝</h2><span class="muted">顶部消耗材料的花纹为绿/蓝/紫，且底部是元宝就兑换；不区分装备/碎片/材料</span></div>
          <div class="mode-row">
            <label><input id="colorGreen" type="checkbox" checked> 绿色</label>
            <label><input id="colorBlue" type="checkbox" checked> 蓝色</label>
            <label><input id="colorPurple" type="checkbox" checked> 紫色</label>
          </div>
          <div class="hint">勾选的颜色只补装备/碎片；上面显式勾选的内力丹、培养丹、天灯等组合仍然优先按名字兑换。</div>
        </div>

        <div class="card">
          <div class="card-head"><h2>按顶部花纹颜色兑换银币</h2><span class="muted">和元宝颜色分开控制；底部是银币时才按这里的颜色兑换</span></div>
          <div class="mode-row">
            <label><input id="silverGreen" type="checkbox" checked> 绿色</label>
            <label><input id="silverBlue" type="checkbox" checked> 蓝色</label>
            <label><input id="silverPurple" type="checkbox" checked> 紫色</label>
          </div>
          <div class="hint">不想用装备/碎片换银币时，把三种颜色都取消即可；蓝色锻造石仍按上面的具名组合换银币。</div>
        </div>

        <div class="card">
          <div class="card-head"><h2>兑换模式</h2><span class="muted">正式模式会真实点击游戏</span></div>
          <div class="mode-row">
            <label><input type="radio" name="mode" value="live"> 正式运行</label>
            <label><input type="radio" name="mode" value="dry"> 试运行（只看当前版面）</label>
          </div>
          <div class="actions">
            <button class="btn ghost" onclick="saveSettings()">保存设置</button>
            <button class="btn primary task-start" onclick="startBot()">开始运行</button>
            <button class="btn danger task-stop" onclick="stopBot()" disabled>停止</button>
          </div>
        </div>

        <div class="card">
          <div class="card-head"><h2>配置备份与恢复</h2><span class="muted">通用工具，不修改游戏内容</span></div>
          <div class="notice">备份 config.yaml 和 gui_settings.json；恢复前会自动再备份一次当前配置。</div>
          <div class="actions" style="margin-top:12px">
            <button class="btn primary" onclick="createBackup()">立即备份</button>
            <button class="btn ghost" onclick="loadBackups()">刷新列表</button>
            <select id="backupSelect" style="min-width:260px"></select>
            <button class="btn ghost" onclick="restoreBackup()">恢复所选</button>
          </div>
        </div>
      </section>

      <section id="page-challenge" class="page">
        <div class="hero" style="background:linear-gradient(120deg,#2b2350,#4e3b9d 58%,#8a6be0)">
          <div>
            <div class="hero-label">DAILY CHALLENGE</div>
            <div class="hero-status">每日挑战</div>
            <div class="hero-sub">魂道与问鼎的自动挑战集中在这里，每个模块可单独运行，也可加入统一调度。</div>
          </div>
          <div class="hero-side">
            <div class="hero-progress-label">模块数量</div>
            <div class="hero-progress">2 个</div>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h2>魂道挑战</h2><span class="muted">自动选择最低战力</span></div>
          <div class="notice">自动读取五个目标战力，优先挑战最低目标，结算后继续；挑战次数用完或没有结算时安全停止。</div>
          <div class="actions" style="margin-top:14px">
            <button class="btn primary task-start" onclick="startSoul()">开始魂道</button>
            <button class="btn ghost" onclick="switchPageByName('soul')">魂道设置</button>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h2>问鼎挑战</h2><span class="muted">挑战 / 购买次数 / 领奖</span></div>
          <div class="notice">按问鼎设置自动挑战、购买次数并领取奖励；停在上一次挑战页面时先确认页面状态。</div>
          <div class="actions" style="margin-top:14px">
            <button class="btn primary task-start" onclick="startWending()">开始问鼎</button>
            <button class="btn ghost" onclick="switchPageByName('wending')">问鼎设置</button>
          </div>
        </div>
      </section>

      <section id="page-soul" class="page">
        <div class="hero" style="background:linear-gradient(120deg,#2b2350,#6b4bd6 58%,#a079ff)">
          <div>
            <div class="hero-label">SOUL ROAD</div>
            <div class="hero-status">魂道自动挑战</div>
            <div class="hero-sub">自动读取 5 个目标的战力，选择最低的挑战；结算后自动返回并继续。</div>
          </div>
          <div class="hero-side">
            <div class="hero-progress-label">挑战进度</div>
            <div class="hero-progress" id="soulProgress">等待开始</div>
          </div>
        </div>

        <div class="metrics">
          <div class="metric"><div class="metric-label">已挑战</div><div class="metric-value" id="mSoulChallenges">0</div><div class="metric-foot">次</div></div>
          <div class="metric"><div class="metric-label">当前任务</div><div class="metric-value" id="mSoulTask">—</div><div class="metric-foot">魂道</div></div>
          <div class="metric"><div class="metric-label">运行状态</div><div class="metric-value" id="mSoulStatus">空闲</div><div class="metric-foot">与禁地兑换互斥</div></div>
          <div class="metric"><div class="metric-label">选择规则</div><div class="metric-value">最低</div><div class="metric-foot">5 个目标中战力最低</div></div>
        </div>

        <div class="card">
          <div class="card-head"><h2>魂道控制</h2><span class="muted">请先停在魂道页面（5 个对手）</span></div>
          <div class="form-grid">
            <div class="field">
              <label for="soulMaxPower">最高战力（亿）</label>
              <input id="soulMaxPower" type="number" min="0" step="0.1" value="0">
              <div class="hint">最低目标高于它时先刷新；0 = 不限制</div>
            </div>
            <div class="field">
              <label for="soulMaxChallenges">目标挑战次数</label>
              <input id="soulMaxChallenges" type="number" min="0" step="1" value="0">
              <div class="hint">达到次数自动停止；0 = 不限</div>
            </div>
            <div class="field">
              <label for="soulFreeRefreshes">免费刷新次数</label>
              <input id="soulFreeRefreshes" type="number" min="0" step="1" value="5">
              <div class="hint">用完后再高也强行挑战最低</div>
            </div>
          </div>
          <div class="actions">
            <button class="btn primary task-start" onclick="startSoul()">开始魂道</button>
            <button class="btn danger task-stop" onclick="stopBot()">停止</button>
            <button class="btn ghost" onclick="switchPageByName('logs')">查看日志</button>
          </div>
          <div class="notice" style="margin-top:14px">
            魂道和禁地兑换不能同时运行；启动魂道前请先停止禁地兑换。每次挑战后会点“返回”，自动换 5 个新对手继续。
          </div>
        </div>
      </section>

      <section id="page-wending" class="page">
        <div class="hero" style="background:linear-gradient(120deg,#173f3a,#2f8a72 58%,#67c7a5)">
          <div>
            <div class="hero-label">WENDING</div>
            <div class="hero-status">问鼎自动挑战</div>
            <div class="hero-sub">自动开始挑战、跳过战斗、购买次数、领取奖励；挑战中优先完成当前对手。</div>
          </div>
          <div class="hero-side">
            <div class="hero-progress-label">挑战进度</div>
            <div class="hero-progress" id="wendingProgress">等待开始</div>
          </div>
        </div>
        <div class="metrics">
          <div class="metric"><div class="metric-label">已挑战</div><div class="metric-value" id="mWendingChallenges">0</div><div class="metric-foot">次</div></div>
          <div class="metric"><div class="metric-label">购买次数</div><div class="metric-value" id="mWendingBuys">0</div><div class="metric-foot">次</div></div>
          <div class="metric"><div class="metric-label">运行状态</div><div class="metric-value" id="mWendingStatus">空闲</div><div class="metric-foot">与禁地/魂道互斥</div></div>
          <div class="metric"><div class="metric-label">奖励</div><div class="metric-value">自动</div><div class="metric-foot">达到目标次数后统一领</div></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>问鼎控制</h2><span class="muted">请先停在问鼎挑战页面</span></div>
          <div class="form-grid">
            <div class="field">
              <label for="wendingMaxChallenges">目标挑战次数</label>
              <input id="wendingMaxChallenges" type="number" min="0" step="1" value="10">
              <div class="hint">达到次数自动停止；0 = 不限</div>
            </div>
            <div class="field">
              <label for="wendingMaxBuys">最多购买次数</label>
              <input id="wendingMaxBuys" type="number" min="0" step="1" value="10">
              <div class="hint">自动购买挑战次数的上限</div>
            </div>
            <div class="field">
              <label>快捷选项</label>
              <label class="check-line"><input id="wendingBuy" type="checkbox" checked> 自动购买挑战次数</label>
              <label class="check-line"><input id="wendingClaim" type="checkbox" checked> 自动领取奖励</label>
            </div>
          </div>
          <div class="actions">
            <button class="btn primary task-start" onclick="startWending()">开始问鼎</button>
            <button class="btn danger task-stop" onclick="stopBot()">停止</button>
            <button class="btn ghost" onclick="switchPageByName('logs')">查看日志</button>
          </div>
          <div class="notice" style="margin-top:14px">
            默认开始挑战后自动跳过战斗；达到目标挑战次数后统一领取奖励。购买次数会消耗游戏资源，请先确认。
          </div>
        </div>
      </section>

      <section id="page-daixing" class="page">
        <div class="card">
          <div class="card-head"><h2>代行司</h2><span class="muted">入口：主城/室内 → 更多 → 代行司</span></div>
          <div class="form-grid">
            <div class="field">
              <label for="daixingStamina">额外补充体力</label>
              <input id="daixingStamina" type="number" min="0" step="10" value="480">
              <div class="hint">默认补 480；0 = 不补充</div>
            </div>
            <div class="field">
              <label>体力来源</label>
              <label class="check-line"><input type="radio" name="daixingSource" value="yuanbao" checked> 使用元宝（默认）</label>
              <label class="check-line"><input type="radio" name="daixingSource" value="chicken"> 使用烧鸡</label>
            </div>
          </div>
          <div class="actions">
            <button class="btn primary task-start" onclick="startDaixing()">开始代行司</button>
            <button class="btn danger task-stop" onclick="stopBot()">停止</button>
            <button class="btn ghost" onclick="switchPageByName('logs')">查看日志</button>
          </div>
          <div class="notice" style="margin-top:14px">
            自动执行：更多 → 代行司 → 开启普通关卡 → 只扫高级关卡 → 选择元宝 → 补充体力 → 开始执行 → 等待结束领奖。若出现代行过程卡住，会尝试点击弹窗右上角 × 后重跑。
          </div>
          <div class="muted" style="margin-top:10px">状态：<span id="daixingProgress">等待开始</span></div>
        </div>
      </section>

      <section id="page-month" class="page">
        <div class="card">
          <div class="card-head"><h2>每日月卡</h2><span class="muted">材料月卡 / 超值月卡</span></div>
          <div class="notice">
            自动进入“活动 → 材料月卡 / 超值月卡”，点击蓝色领取按钮并确认奖励弹窗。已领取的月卡会自动跳过。
          </div>
          <div class="actions" style="margin-top:14px">
            <button class="btn primary task-start" onclick="startMonthCard()">领取月卡奖励</button>
            <button class="btn danger task-stop" onclick="stopBot()">停止</button>
            <button class="btn ghost" onclick="switchPageByName('logs')">查看日志</button>
          </div>
        </div>
      </section>

      <section id="page-logs" class="page">
        <div class="card">
          <div class="card-head">
            <h2>运行日志</h2>
            <div class="log-head-actions">
              <span id="logCount">0 行</span>
              <input id="logFilterPage" placeholder="筛选日志…" oninput="applyLogFilter()" style="width:140px;padding:6px 8px;border:1px solid var(--line);background:#fff;font-size:12px">
              <button class="btn ghost" onclick="openLogs()">打开日志目录</button>
              <button class="btn ghost" onclick="openFailures()">失败现场</button>
              <button class="btn ghost" onclick="clearLog()">清空日志</button>
            </div>
          </div>
          <pre id="logFull" class="log full"></pre>
        </div>
      </section>

      <section id="page-help" class="page">
        <div class="card">
          <div class="card-head"><h2>使用步骤</h2></div>
          <ol class="help-list">
            <li>打开 MuMu，进入游戏，手动停在“禁地寻宝”页面：主城 → 活动 → 顶部图标栏慢慢向左滑 → 点禁地寻宝。</li>
            <li>回到本控制台，先在“禁地兑换”里选择组合和参数。</li>
            <li>第一次建议选“试运行”，点“开始运行”，看日志和识别框是否正确。</li>
            <li>确认无误后选“正式运行”，点“开始运行”。</li>
            <li>正式运行会真实点击；停止时点调度器标题栏的“停止”，或在侧边栏“关闭小助手”。</li>
          </ol>
        </div>
        <div class="card">
          <div class="card-head"><h2>参数说明</h2></div>
          <ul class="help-list">
            <li>所有组合都是「上方道具 → 下方目标」；在“兑换组合”里逐项开关，只点下方“换”。</li>
            <li><code>目标贡献值</code>：例如填 5000，当前贡献值达到 5000 后自动停止；0 = 不启用。</li>
            <li><code>兑换次数=0</code>：不限次数，直到刷新/时间安全上限。</li>
            <li><code>刷新次数=0</code>：不限制刷新次数；默认 2000 是安全上限。</li>
            <li><code>连续异常停止=0</code>：兑换失败只跳过本列，刷新后继续尝试；大于 0 才按连续异常阈值停止。</li>
            <li><code>点击按压=80ms</code>：点不动时可以改 100~120。</li>
            <li><b>装备/碎片</b>：同一装备和对应碎片共用一个开关，优先兑换完整装备，装备不足自动切换碎片；橙色已排除。</li>
            <li><b>首次使用</b>：所有具名兑换组合默认关闭；可开启具名组合，或使用下方的花纹颜色规则。</li>
            <li><b>魂道/问鼎奖励</b>：达到目标挑战次数后，统一领取一次奖励，直到没有可领取项。</li>
          </ul>
        </div>
        <div class="card">
          <div class="card-head"><h2>注意</h2></div>
          <div class="notice">本工具只通过 ADB 截图和点击，不读取内存、不修改游戏文件。游戏自动化可能违反用户协议，请自行评估风险；建议先用试运行和小额度验证。</div>
        </div>
        <div class="card" id="disclaimerHelp" style="display:none">
          <div class="card-head"><h2>免责声明</h2></div>
          <div class="disclaimer-body" id="disclaimerHelpBody"></div>
        </div>
      </section>
    </div>
  </main>
</div>
<div class="modal" id="updateModal">
  <div class="modal-card">
    <h2>检查更新</h2>
    <div class="modal-meta" id="updateMeta">正在读取版本信息…</div>
    <div class="release-notes" id="updateNotes"></div>
    <div class="modal-actions">
      <button class="btn ghost" onclick="closeUpdate()">关闭</button>
      <button class="btn ghost" id="updateLocalBtn" onclick="applyLocalUpdate()">本地 update.zip</button>
      <button class="btn primary" id="updateApplyBtn" onclick="applyUpdate()" disabled>立即更新</button>
    </div>
  </div>
</div>
<div class="modal" id="schedulerModal">
  <div class="modal-card" style="max-width:720px">
    <h2>调度设置</h2>
    <div class="modal-meta">勾选要加入统一调度的模块；设置会写入配置。</div>
    <div id="schedulerSettingsHost"></div>
    <div class="modal-actions">
      <button class="btn ghost" onclick="closeSchedulerSettings()">关闭</button>
      <button class="btn primary" onclick="saveSchedulerMembers().then(closeSchedulerSettings)">保存设置</button>
    </div>
  </div>
</div>
<div class="modal" id="failureModal">
  <div class="modal-card" style="max-width:900px">
    <h2>失败现场</h2>
    <div class="modal-meta">最近 50 次识别/流程失败，点击截图可放大。</div>
    <div id="failureList" style="max-height:60vh;overflow:auto;margin-top:12px"></div>
    <div class="modal-actions">
      <button class="btn ghost" onclick="openFailureFolder()">打开目录</button>
      <button class="btn primary" onclick="closeFailures()">关闭</button>
    </div>
  </div>
</div>
<div class="modal" id="disclaimerModal">
  <div class="modal-card disclaimer-card">
    <h2>免责声明</h2>
    <div class="modal-meta">首次使用必须阅读并勾选同意，之后可在“使用帮助”中查看。</div>
    <div class="disclaimer-body" id="disclaimerModalBody"></div>
    <label class="disclaimer-check">
      <input type="checkbox" id="disclaimerAgree" onchange="toggleDisclaimer()">
      <span>我已阅读并理解以上内容，自愿承担使用本工具的风险。</span>
    </label>
    <div class="modal-actions">
      <button class="btn primary" id="disclaimerBtn" onclick="acceptDisclaimer()" disabled>同意并继续</button>
    </div>
  </div>
</div>
<div class="toast" id="toast"></div>

<script>
if(window.desktopWindow) document.body.classList.add('electron');
let targets = [], anyBottom = {}, logLines = [], logOffset = 0, running = false, pollTimer = null, currentPage = 'overview';
let logAutoScroll = true, adbInstances = [], adbLoaded = false, adbScanning = false, selectedSerial = '', schedulerTasks = [], schedulerStatus = {};
let disclaimerAccepted = false, wasRunning = false;
let latestState = {};
function enableNotifications(){
  if(!('Notification' in window)) { toast('当前环境不支持桌面通知'); return; }
  if(Notification.permission === 'default') Notification.requestPermission();
}
function notifyDone(status){
  if(!$('notifyDone') || !$('notifyDone').checked) return;
  if(!('Notification' in window) || Notification.permission !== 'granted') return;
  try { new Notification('秦时明月小助手', {body: '任务结束：' + status}); } catch(e){}
}
const DISCLAIMER_HTML = `
<p><b>1. 工具性质</b>：本工具仅通过 ADB 截图和模拟点击辅助操作，不读取或修改游戏内存、不修改游戏文件、不提供账号、外挂、破解或代充服务。</p>
<p><b>2. 账号风险</b>：游戏自动化可能违反游戏用户协议，可能导致账号被警告、限制或封禁。请在使用前自行评估风险，并遵守游戏规则及当地法律法规。</p>
<p><b>3. 操作风险</b>：自动兑换、刷新、挑战会真实消耗游戏内元宝、贡献值、挑战次数等资源。请先用“试运行”和少量资源验证识别、坐标和组合是否正确。</p>
<p><b>4. 责任范围</b>：因使用或无法使用本工具造成的账号损失、道具/元宝损失、数据丢失、设备异常、封禁或其他直接/间接损失，作者不承担任何责任。</p>
<p><b>5. 数据与配置</b>：配置、日志和截图保存在本地，由使用者自行保管；请勿把包含账号信息的截图或日志公开发布。</p>
<p><b>6. 同意</b>：勾选并点击“同意并继续”后，表示你已阅读、理解并接受以上全部内容。</p>
`;

function $(id){ return document.getElementById(id); }
function normalizeAdbInput(value){
  let v = String(value || '').trim().replace(/[。，]/g, '.').replace(/：/g, ':').replace(/\s+/g, '');
  v = v.replace(/127\.0\.0\.1\./g, '127.0.0.1:');
  if(/^\d+$/.test(v)){
    const port = parseInt(v, 10);
    if(port >= 1000 && port <= 65535) v = '127.0.0.1:' + port;
  }
  return v;
}
function selectedAdb(){ return normalizeAdbInput($('serial') ? $('serial').value : ''); }
function initDisclaimer(accepted){
  $('disclaimerModalBody').innerHTML = DISCLAIMER_HTML;
  $('disclaimerHelpBody').innerHTML = DISCLAIMER_HTML;
  disclaimerAccepted = !!accepted;
  $('disclaimerHelp').style.display = accepted ? '' : 'none';
  if(!accepted){
    $('disclaimerAgree').checked = false;
    $('disclaimerBtn').disabled = true;
    $('disclaimerModal').classList.add('show');
  } else {
    $('disclaimerModal').classList.remove('show');
  }
}
function toggleDisclaimer(){
  $('disclaimerBtn').disabled = !$('disclaimerAgree').checked;
}
async function acceptDisclaimer(){
  if(!$('disclaimerAgree').checked){ toast('请先勾选同意'); return; }
  try {
    await api('/api/disclaimer/accept', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({accepted:true})});
    disclaimerAccepted = true;
    $('disclaimerModal').classList.remove('show');
    $('disclaimerHelp').style.display = '';
    toast('已同意免责声明');
  } catch(e){ toast('保存同意状态失败：' + e.message, 5000); }
}
function toast(msg, ms){
  const t = $('toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(t._timer); t._timer = setTimeout(()=>t.classList.remove('show'), ms || 3200);
}
async function api(url, options){
  const res = await fetch(url, options);
  let data = {};
  try { data = await res.json(); } catch(e) {}
  if(!res.ok || data.ok === false){ throw new Error(data.error || data.message || ('HTTP ' + res.status)); }
  return data;
}
function switchPage(page, btn){
  currentPage = page;
  document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));
  const target = $('page-' + page); if(target) target.classList.add('active');
  document.querySelectorAll('.nav-item,.rail-item').forEach(b=>b.classList.remove('active'));
  document.querySelectorAll('[data-page="'+page+'"]').forEach(b=>{
    b.classList.add('active');
    const group = b.closest('details.menu-group');
    if(group) group.open = true;
  });
  const item = document.querySelector('.nav-item[data-page="'+page+'"]') || document.querySelector('.rail-item[data-page="'+page+'"]');
  const title = item ? (item.getAttribute('data-title') || '总览') : '总览';
  $('pageTitle').textContent = title;
  $('crumbPage').textContent = title;
  $('btnStart').textContent = '开始';
  if(page === 'adb' && !adbLoaded) scanAdb();
  if(history.replaceState) history.replaceState(null, '', '#' + page);
  window.scrollTo({top:0, behavior:'smooth'});
  if(logLines.length) rebuildLogDisplay();
  if(page === 'logs' && logAutoScroll){
    requestAnimationFrame(()=>{
      const el = $('logFull');
      if(el) el.scrollTop = el.scrollHeight;
    });
  }
}
function switchPageByName(page){ switchPage(page, null); }
document.querySelectorAll('.nav-item[data-page],.rail-item[data-page]').forEach(btn=>{
  btn.addEventListener('click', ()=>switchPage(btn.dataset.page, btn));
});

function settingsFromForm(){
  const combos = {};
  document.querySelectorAll('[data-combo-key]').forEach(cb => {
    combos[cb.dataset.comboKey] = !!cb.checked;
  });
  const mode = document.querySelector('input[name="mode"]:checked');
  return {
    max_exchanges: $('max_exchanges').value,
    max_refreshes: $('max_refreshes').value,
    max_runtime_minutes: $('max_runtime_minutes').value,
    target_contribution: $('target_contribution').value,
    contribution_check_interval: $('contribution_check_interval').value,
    contribution_near_target: $('contribution_near_target').value,
    max_exchange_failures: $('max_exchange_failures').value,
    click_ms: $('click_ms').value,
    fast_mode: $('fastMode').checked,
    serial: selectedAdb(),
    mode: mode ? mode.value : 'live',
    color_groups: [
      $('colorGreen').checked ? 'green' : null,
      $('colorBlue').checked ? 'blue' : null,
      $('colorPurple').checked ? 'purple' : null
    ].filter(Boolean),
    color_groups_silver: [
      $('silverGreen').checked ? 'green' : null,
      $('silverBlue').checked ? 'blue' : null,
      $('silverPurple').checked ? 'purple' : null
    ].filter(Boolean),
    combos
  };
}
function fillForm(s){
  $('max_exchanges').value = s.max_exchanges;
  $('max_refreshes').value = s.max_refreshes;
  $('max_runtime_minutes').value = s.max_runtime_minutes;
  $('target_contribution').value = s.target_contribution;
  $('contribution_check_interval').value = s.contribution_check_interval;
  $('contribution_near_target').value = s.contribution_near_target;
  $('max_exchange_failures').value = s.max_exchange_failures;
  $('click_ms').value = s.click_ms;
  if($('fastMode')) $('fastMode').checked = !!s.fast_mode;
  $('serial').value = s.serial;
  const mode = document.querySelector('input[name="mode"][value="'+(s.mode || 'live')+'"]');
  if(mode) mode.checked = true;
  const cg = s.color_groups || ['green','blue','purple'];
  if($('colorGreen')) $('colorGreen').checked = cg.includes('green');
  if($('colorBlue')) $('colorBlue').checked = cg.includes('blue');
  if($('colorPurple')) $('colorPurple').checked = cg.includes('purple');
  const cs = s.color_groups_silver || ['green','blue','purple'];
  if($('silverGreen')) $('silverGreen').checked = cs.includes('green');
  if($('silverBlue')) $('silverBlue').checked = cs.includes('blue');
  if($('silverPurple')) $('silverPurple').checked = cs.includes('purple');
  const combos = s.combinations || [];
  for(const c of combos){
    const cb = document.querySelector('[data-combo-key="'+c.key+'"]');
    if(cb) cb.checked = !!c.enabled;
  }
}
function fillSoulForm(soul){
  soul = soul || {};
  if($('soulMaxPower')) $('soulMaxPower').value = soul.max_power !== undefined ? soul.max_power : 0;
  if($('soulMaxChallenges')) $('soulMaxChallenges').value = soul.max_challenges !== undefined ? soul.max_challenges : 0;
  if($('soulFreeRefreshes')) $('soulFreeRefreshes').value = soul.free_refreshes !== undefined ? soul.free_refreshes : 5;
}
function soulSettingsFromForm(){
  return {soul: {
    max_power: $('soulMaxPower').value,
    max_challenges: $('soulMaxChallenges').value,
    free_refreshes: $('soulFreeRefreshes').value,
    serial: selectedAdb()
  }};
}
function fillWendingForm(wd){
  wd = wd || {};
  if($('wendingMaxChallenges')) $('wendingMaxChallenges').value = wd.max_challenges !== undefined ? wd.max_challenges : 10;
  if($('wendingMaxBuys')) $('wendingMaxBuys').value = wd.max_buys !== undefined ? wd.max_buys : 10;
  if($('wendingBuy')) $('wendingBuy').checked = wd.buy_attempts !== false;
  if($('wendingClaim')) $('wendingClaim').checked = wd.claim_rewards !== false;
}
function wendingSettingsFromForm(){
  return {wending: {
    max_challenges: $('wendingMaxChallenges').value,
    max_buys: $('wendingMaxBuys').value,
    buy_attempts: !!$('wendingBuy').checked,
    claim_rewards: !!$('wendingClaim').checked,
    serial: selectedAdb()
  }};
}
function fillDaixingForm(data){
  data = data || {};
  if($('daixingStamina')) $('daixingStamina').value = data.stamina_extra !== undefined ? data.stamina_extra : 480;
  const source = data.source === 'chicken' ? 'chicken' : 'yuanbao';
  const radio = document.querySelector('input[name="daixingSource"][value="'+source+'"]');
  if(radio) radio.checked = true;
}
function fillHunpoForm(data){
  data = data || {};
  const colors = data.colors || ['orange','purple','blue'];
  if($('hunpoColorOrange')) $('hunpoColorOrange').checked = colors.includes('orange');
  if($('hunpoColorPurple')) $('hunpoColorPurple').checked = colors.includes('purple');
  if($('hunpoColorBlue')) $('hunpoColorBlue').checked = colors.includes('blue');
  if($('hunpoDrawBatches')) $('hunpoDrawBatches').value = data.draw_batches !== undefined ? data.draw_batches : 0;
}
function buildCombos(combinations){
  const box = $('combos'); box.innerHTML = '';
  const list = combinations || [];
  const order = ['兑换元宝','元宝兑换材料','银币兑换'];
  const groups = {};
  for(const c of list){
    const cat = c.category || '其他道具';
    if(!groups[cat]) groups[cat] = [];
    groups[cat].push(c);
  }
  const cats = order.filter(c => groups[c]).concat(Object.keys(groups).filter(c => !order.includes(c)));
  function bindActions(scope, header){
    const actions = document.createElement('span'); actions.className = 'group-actions'; actions.textContent = '全选 / 清空';
    actions.onclick = () => {
      const boxes = [...scope.querySelectorAll('[data-combo-key]')];
      const allOn = boxes.every(b => b.checked);
      boxes.forEach(b => b.checked = !allOn);
    };
    header.appendChild(actions);
  }
  function makeGrid(items){
    const grid = document.createElement('div'); grid.className = 'combo-grid';
    for(const c of items){
      const label = document.createElement('label'); label.className = 'combo-card';
      const cb = document.createElement('input'); cb.type = 'checkbox'; cb.dataset.comboKey = c.key; cb.checked = !!c.enabled;
      const span = document.createElement('span'); span.className = 'name';
      span.textContent = (c.label || c.key).replace(/（碎片）/g, '');
      label.appendChild(cb); label.appendChild(span);
      grid.appendChild(label);
    }
    return grid;
  }
  for(const cat of cats){
    const items = groups[cat];
    const sec = document.createElement('div'); sec.className = 'combo-group';
    const h = document.createElement('h3');
    const name = document.createElement('span'); name.textContent = cat;
    const count = document.createElement('span'); count.className = 'count'; count.textContent = items.length + ' 项';
    h.appendChild(name); h.appendChild(count);
    bindActions(sec, h);
    sec.appendChild(h);

    const subs = {};
    for(const c of items){
      const sub = c.subgroup || '';
      if(!subs[sub]) subs[sub] = [];
      subs[sub].push(c);
    }
    const subKeys = Object.keys(subs).filter(k => k).concat(subs[''] ? [''] : []);
    if(subKeys.length === 1){
      // A category with one subgroup should use one grid; otherwise its
      // single-item subgroup and the remaining items each take a full row.
      sec.appendChild(makeGrid(items));
      box.appendChild(sec);
      continue;
    }
    for(const sub of subKeys){
      const subItems = subs[sub];
      if(!sub){
        sec.appendChild(makeGrid(subItems));
        continue;
      }
      const subSec = document.createElement('div'); subSec.className = 'combo-subgroup';
      const subH = document.createElement('h4');
      const subName = document.createElement('span'); subName.textContent = sub;
      const subCount = document.createElement('span'); subCount.className = 'count'; subCount.textContent = subItems.length + ' 项';
      subH.appendChild(subName); subH.appendChild(subCount);
      bindActions(subSec, subH);
      subSec.appendChild(subH);
      subSec.appendChild(makeGrid(subItems));
      sec.appendChild(subSec);
    }
    box.appendChild(sec);
  }
}
async function loadConfig(){
  const data = await api('/api/config');
  targets = data.targets || [];
  anyBottom = data.any_bottom || {};
  const s = data.settings || {};
  buildCombos(data.combinations || s.combinations || []);
  fillForm(s);
  schedulerTasks = s.scheduler_tasks || [];
  applySchedulerMembers(s.scheduler_members || {});
  if($('schedLoop')) $('schedLoop').checked = !!s.scheduler_loop;
  if($('schedInterval')) $('schedInterval').value = s.scheduler_interval || 30;
  renderSchedulerBoard(schedulerTasks, {});
  loadBackups().catch(()=>{});
  refreshSchedulerStatus().catch(()=>{});
  fillSoulForm(s.soul || {});
  fillWendingForm(s.wending || {});
  fillDaixingForm(s.daixing || {});
  fillHunpoForm(s.hunpo || {});
  selectedSerial = selectedAdb();
  if($('adbCurrent')) $('adbCurrent').value = selectedSerial;
  initDisclaimer(!!data.disclaimer_accepted);
  renderRailInstances();
  if(!adbLoaded) scanAdb();
  poll();
}
async function saveSettings(silent){
  try {
    await api('/api/save', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(settingsFromForm())});
    if(!silent) toast('设置已保存');
    return true;
  } catch(e){
    if(!silent) toast('保存失败：' + e.message, 5000);
    return false;
  }
}
function openSchedulerSettings(){
  const host = $('schedulerSettingsHost');
  const src = $('taskSchedulerSettings');
  if(host && src){
    host.appendChild(src);
    src.style.display = 'block';
  }
  $('schedulerModal').classList.add('show');
}
function closeSchedulerSettings(){ $('schedulerModal').classList.remove('show'); }

function startCurrentTask(){
  if(currentPage === 'overview') return startScheduler();
  if(currentPage === 'adb') return scanAdb();
  if(currentPage === 'soul') return startSoul();
  if(currentPage === 'wending') return startWending();
  if(currentPage === 'challenge'){ toast('请在下方选择“开始魂道”或“开始问鼎”'); return; }
  if(currentPage === 'daixing') return startDaixing();
  if(currentPage === 'month') return startMonthCard();
  return startBot();
}
async function startSoul(){
  if(!disclaimerAccepted){
    $('disclaimerModal').classList.add('show');
    toast('请先阅读并同意免责声明');
    return;
  }
  try {
    await api('/api/soul/start', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(soulSettingsFromForm())});
    resetLog();
    toast('魂道已启动');
    poll();
  } catch(e){ toast('启动失败：' + e.message, 5000); }
}
async function startWending(){
  if(!disclaimerAccepted){
    $('disclaimerModal').classList.add('show');
    toast('请先阅读并同意免责声明');
    return;
  }
  try {
    await api('/api/wending/start', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(wendingSettingsFromForm())});
    resetLog();
    toast('问鼎已启动');
    poll();
  } catch(e){ toast('启动失败：' + e.message, 5000); }
}

async function startDaixing(){
  if(!disclaimerAccepted){
    $('disclaimerModal').classList.add('show');
    toast('请先阅读并同意免责声明');
    return;
  }
  const source = document.querySelector('input[name="daixingSource"]:checked');
  const payload = {
    stamina_extra: parseInt($('daixingStamina').value || '0', 10),
    source: source ? source.value : 'yuanbao',
    serial: selectedAdb()
  };
  try {
    await api('/api/daixing/start', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    resetLog();
    if($('mDaixingStamina')) $('mDaixingStamina').textContent = payload.stamina_extra;
    toast('代行司已启动');
    poll();
  } catch(e){ toast('启动失败：' + e.message, 5000); }
}
function applySchedulerMembers(members){
  const map = {
    schedTreasure: 'treasure',
    schedSoul: 'soul_road',
    schedWending: 'wending',
    schedDaixing: 'daixing',
    schedMonth: 'month_card',
    schedHunpo: 'hunpo'
  };
  Object.keys(map).forEach(id => {
    if($(id) && Object.prototype.hasOwnProperty.call(members, map[id])){
      $(id).checked = !!members[map[id]];
    }
  });
}

async function testDevice(){
  const box = $('deviceTestResult');
  if(box) box.textContent = '正在自检…';
  try {
    const r = await api('/api/device/test');
    const d = r.device || {};
    if(box) box.innerHTML = 'ADB：' + escapeHtml(d.serial || '—') + ' · 分辨率：' + escapeHtml((d.resolution || []).join('×')) + ' · 页面：' + escapeHtml(d.page || '未识别') + ' · 分数：' + escapeHtml(d.score || 0);
  } catch(e){ if(box) box.textContent = '自检失败：' + e.message; }
}

async function loadBackups(){
  const r = await api('/api/backup/list');
  const sel = $('backupSelect');
  if(!sel) return;
  const rows = r.backups || [];
  sel.innerHTML = rows.length ? rows.map(b => '<option value="' + b.name + '">' + b.name + ' · ' + b.files + ' 文件</option>').join('') : '<option value="">暂无备份</option>';
}

async function createBackup(){
  try {
    await api('/api/backup/create', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
    toast('配置已备份');
    loadBackups();
  } catch(e){ toast('备份失败：' + e.message, 5000); }
}

async function restoreBackup(){
  const sel = $('backupSelect');
  const name = sel ? sel.value : '';
  if(!name) { toast('请先选择备份'); return; }
  if(!confirm('恢复备份会覆盖当前配置，确定继续？')) return;
  try {
    await api('/api/backup/restore', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name:name})});
    toast('配置已恢复');
    await loadConfig();
  } catch(e){ toast('恢复失败：' + e.message, 5000); }
}

async function refreshSchedulerStatus(){
  const r = await api('/api/scheduler/status');
  schedulerStatus = {};
  (r.tasks || []).forEach(t => schedulerStatus[t.name] = t);
  renderSchedulerBoard(schedulerTasks, latestState);
}

function syncSchedulerTasksFromForm(){
  const map = {
    treasure: 'schedTreasure', soul_road: 'schedSoul', wending: 'schedWending',
    daixing: 'schedDaixing', month_card: 'schedMonth', hunpo: 'schedHunpo'
  };
  (schedulerTasks || []).forEach(t => {
    const el = $(map[t.name]);
    if(el) t.enabled = el.checked;
  });
  renderSchedulerBoard(schedulerTasks, {running: running, task: null, current_subtask: null});
}

async function saveSchedulerMembers(){
  syncSchedulerTasksFromForm();
  const tasks = [
    {name:'treasure', enabled: $('schedTreasure').checked},
    {name:'soul_road', enabled: $('schedSoul').checked},
    {name:'wending', enabled: $('schedWending').checked},
    {name:'daixing', enabled: $('schedDaixing').checked},
    {name:'month_card', enabled: $('schedMonth').checked},
    {name:'hunpo', enabled: $('schedHunpo').checked}
  ];
  const payload = {
    tasks: tasks,
    loop: $('schedLoop').checked,
    interval: parseInt($('schedInterval').value || '30', 10)
  };
  try {
    await persistSchedulerInputs(tasks);
    await api('/api/scheduler/members', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    toast('调度和模块设置已保存');
  } catch(e){ toast('保存失败：' + e.message, 5000); }
}

async function persistSchedulerInputs(tasks){
  const active = name => (tasks || []).some(t => t.name === name && t.enabled);
  if(active('treasure')){
    const saved = await saveSettings(true);
    if(!saved) throw new Error('禁地兑换设置保存失败');
  } else {
    await api('/api/serial/save', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({serial: selectedAdb()})
    });
  }
  const payloads = [];
  if(active('soul_road')) payloads.push(['/api/soul/save', soulSettingsFromForm()]);
  if(active('wending')) payloads.push(['/api/wending/save', wendingSettingsFromForm()]);
  if(active('daixing')) payloads.push(['/api/daixing/save', {
      stamina_extra: parseInt($('daixingStamina').value || '0', 10),
      source: (document.querySelector('input[name="daixingSource"]:checked') || {}).value || 'yuanbao',
      serial: selectedAdb()
    }]);
  if(active('hunpo')) payloads.push(['/api/hunpo/save', {
      colors: ['orange','purple','blue'].filter(c => {
        const el = $('hunpoColor'+c.charAt(0).toUpperCase()+c.slice(1));
        return el && el.checked;
      }),
      draw_batches: parseInt($('hunpoDrawBatches').value || '0', 10),
      serial: selectedAdb()
    }]);
  for(const [url, payload] of payloads){
    await api(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
  }
}

async function startScheduler(){
  syncSchedulerTasksFromForm();
  if(!disclaimerAccepted){
    $('disclaimerModal').classList.add('show');
    toast('请先阅读并同意免责声明');
    return;
  }
  const tasks = [
    {name:'treasure', enabled: $('schedTreasure').checked},
    {name:'soul_road', enabled: $('schedSoul').checked},
    {name:'wending', enabled: $('schedWending').checked},
    {name:'daixing', enabled: $('schedDaixing').checked},
    {name:'month_card', enabled: $('schedMonth').checked},
    {name:'hunpo', enabled: $('schedHunpo').checked}
  ];
  if(!tasks.some(t=>t.enabled)){
    toast('请至少选择一个调度模块');
    return;
  }
  if(!confirm('统一调度会按优先级依次执行所选模块，确定开始吗？')) return;
  const payload = {
    tasks: tasks,
    loop: $('schedLoop').checked,
    interval: parseInt($('schedInterval').value || '30', 10)
  };
  try {
    await persistSchedulerInputs(tasks);
    await api('/api/scheduler/start', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    resetLog();
    toast('统一调度已启动');
    poll();
  } catch(e){ toast('启动失败：' + e.message, 5000); }
}

async function startHunpo(){
  if(!disclaimerAccepted){
    $('disclaimerModal').classList.add('show');
    toast('请先阅读并同意免责声明');
    return;
  }
  const colors = [];
  if($('hunpoColorOrange').checked) colors.push('orange');
  if($('hunpoColorPurple').checked) colors.push('purple');
  if($('hunpoColorBlue').checked) colors.push('blue');
  if(!colors.length){
    toast('请至少勾选一种魂魄颜色');
    return;
  }
  const payload = {
    colors: colors,
    draw_batches: parseInt($('hunpoDrawBatches').value || '0', 10),
    serial: selectedAdb()
  };
  try {
    await api('/api/hunpo/start', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    resetLog();
    toast('魂魄兑换已启动');
    poll();
  } catch(e){ toast('启动失败：' + e.message, 5000); }
}

async function startMonthCard(){
  if(!disclaimerAccepted){
    $('disclaimerModal').classList.add('show');
    toast('请先阅读并同意免责声明');
    return;
  }
  try {
    const payload = {serial: selectedAdb()};
    await api('/api/month/start', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    resetLog();
    toast('月卡领取已启动');
    poll();
  } catch(e){ toast('启动失败：' + e.message, 5000); }
}

async function startBot(){
  if(!disclaimerAccepted){
    $('disclaimerModal').classList.add('show');
    toast('请先阅读并同意免责声明');
    return;
  }
  const s = settingsFromForm();
  if(s.mode === 'live' && !confirm('正式运行会真实点击游戏，确定开始吗？')) return;
  try {
    await api('/api/start', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(s)});
    resetLog();
    toast('已启动');
    poll();
  } catch(e){ toast('启动失败：' + e.message, 5000); }
}
async function stopBot(){
  try { await api('/api/stop', {method:'POST'}); toast('正在停止…'); poll(); }
  catch(e){ toast('停止失败：' + e.message, 5000); }
}
async function clearLog(){
  try { await api('/api/clear', {method:'POST'}); resetLog(); }
  catch(e){ toast('清空失败：' + e.message); }
}
async function openLogs(){
  try { await api('/api/open_logs', {method:'POST'}); }
  catch(e){ toast('打开失败：' + e.message); }
}
async function openFailures(){
  try {
    const r = await api('/api/failures/list');
    const items = r.items || [];
    const box = $('failureList');
    if(!items.length){ box.innerHTML = '<div class="muted">暂无失败记录。</div>'; }
    else {
      box.innerHTML = items.map(it => {
        const name = it.image || '';
        const url = '/api/failure/file?name=' + encodeURIComponent(name);
        return '<div style="display:flex;gap:12px;align-items:center;border-bottom:1px solid #e5e7eb;padding:8px 0">'
          + '<a href="'+url+'" target="_blank"><img src="'+url+'" style="width:160px;max-height:100px;object-fit:contain;background:#111;border-radius:6px"></a>'
          + '<div><b>'+escapeHtml(it.label || '')+'</b><div class="muted">'+escapeHtml(it.time || '')+'</div>'
          + '<div class="muted">'+escapeHtml(it.error || '')+'</div></div></div>';
      }).join('');
    }
    $('failureModal').classList.add('show');
  } catch(e){ toast('读取失败：' + e.message); }
}
function closeFailures(){ $('failureModal').classList.remove('show'); }
async function openFailureFolder(){
  try { await api('/api/open_failures', {method:'POST'}); }
  catch(e){ toast('打开失败：' + e.message); }
}
async function scanAdb(notify){
  if(adbScanning) return false;
  adbScanning = true;
  if($('adbScanHint')) $('adbScanHint').textContent = '正在扫描 MuMu 实例和 ADB 设备…';
  let ok = false;
  try {
    const data = await api('/api/adb/scan');
    adbInstances = data.instances || [];
    adbLoaded = true;
    if(!selectedSerial){
      const preferred = adbInstances.find(x => x.game) || adbInstances.find(x => x.online);
      if(preferred && preferred.serial) selectedSerial = preferred.serial;
    }
    if($('adbCurrent')) $('adbCurrent').value = selectedSerial || '';
    renderAdb();
    renderRailInstances();
    if($('adbScanHint')){
      const online = adbInstances.filter(x => x.online).length;
      let hint = '识别到 ' + adbInstances.length + ' 个实例，' + online + ' 个在线。' + (data.adb ? ' ADB: ' + data.adb : '');
      const cur = adbInstances.find(x => x.serial && x.serial === selectedSerial);
      if(cur && !cur.online) hint += ' 当前地址未在线，请启动对应实例或选择其他地址。';
      $('adbScanHint').textContent = hint;
    }
    if(notify) toast('已识别到 ' + adbInstances.length + ' 个实例');
    ok = true;
  } catch(e) {
    adbLoaded = true;
    if($('adbScanHint')) $('adbScanHint').textContent = '识别失败：' + e.message;
    toast('ADB 识别失败：' + e.message, 5000);
  } finally {
    adbScanning = false;
    renderRailInstances();
  }
  return ok;
}
function refreshAdbInstances(){ scanAdb(true); }
function renderRailInstances(){
  const box = $('railInstances');
  if(!box) return;
  box.innerHTML = '';
  if(!adbLoaded){
    box.innerHTML = '<div class="rail-empty">识别中…</div>';
    return;
  }
  if(!adbInstances.length){
    box.innerHTML = '<div class="rail-empty">无实例</div>';
    return;
  }
  adbInstances.forEach((it, index) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'rail-instance' +
      (it.serial && it.serial === selectedSerial ? ' active' : '') +
      (!it.online ? ' offline' : '');
    button.title = (it.name || 'ADB 设备') +
      (it.serial ? ' · ' + it.serial : '') + (it.online ? '' : ' · 未在线');
    button.innerHTML = '<img class="rail-icon" src="/gui/icon/run.svg" alt=""><span>实例' + (index + 1) + '</span>';
    if(it.serial) button.onclick = () => useAdb(it.serial);
    box.appendChild(button);
  });
}
function renderAdb(){
  const box = $('adbList');
  if(!box) return;
  box.innerHTML = '';
  if(!adbInstances.length){
    const empty = document.createElement('div'); empty.className = 'empty'; empty.textContent = '没有识别到设备'; box.appendChild(empty);
    return;
  }
  for(const it of adbInstances){
    const row = document.createElement('div');
    row.className = 'adb-item' + (it.serial && it.serial === selectedSerial ? ' selected' : '') + (!it.online ? ' offline' : '');
    const radio = document.createElement('input');
    radio.type = 'radio'; radio.className = 'adb-radio'; radio.name = 'adbSel';
    radio.checked = !!(it.serial && it.serial === selectedSerial);
    radio.disabled = !it.serial;
    radio.onchange = () => useAdb(it.serial);
    const meta = document.createElement('div'); meta.className = 'adb-meta';
    const name = document.createElement('div'); name.className = 'adb-name';
    name.textContent = (it.source === 'MuMu' ? 'MuMu · ' : '') + (it.name || 'ADB 设备');
    const serial = document.createElement('div'); serial.className = 'adb-serial';
    serial.textContent = it.serial || '（未启动，无 ADB 地址）';
    const sub = document.createElement('div'); sub.className = 'adb-sub';
    sub.textContent = (it.state || '') + (it.focus ? ' · ' + it.focus : '');
    meta.appendChild(name); meta.appendChild(serial); meta.appendChild(sub);
    if(it.game){
      const b = document.createElement('span'); b.className = 'adb-badge game'; b.textContent = '游戏运行中'; name.appendChild(b);
    } else if(it.online){
      const b = document.createElement('span'); b.className = 'adb-badge online'; b.textContent = '在线'; name.appendChild(b);
    } else {
      const b = document.createElement('span'); b.className = 'adb-badge'; b.textContent = '未启动'; name.appendChild(b);
    }
    const actions = document.createElement('div'); actions.className = 'adb-actions';
    const copy = document.createElement('button'); copy.className = 'btn ghost mini'; copy.textContent = '复制'; copy.disabled = !it.serial;
    copy.onclick = () => copyText(it.serial);
    const use = document.createElement('button'); use.className = 'btn primary mini'; use.textContent = '使用'; use.disabled = !it.serial;
    use.onclick = () => useAdb(it.serial);
    actions.appendChild(copy); actions.appendChild(use);
    row.appendChild(radio); row.appendChild(meta); row.appendChild(actions);
    box.appendChild(row);
  }
}
function useAdb(serial){
  serial = normalizeAdbInput(serial);
  if(!serial) return;
  selectedSerial = serial;
  if($('serial')) $('serial').value = serial;
  if($('adbCurrent')) $('adbCurrent').value = serial;
  renderAdb();
  renderRailInstances();
  toast('已选择 ADB：' + serial + '（启动时生效）');
  saveSettings(true);
}
function applyManualAdb(){
  const v = normalizeAdbInput($('adbCurrent') ? $('adbCurrent').value : '');
  if(!v){ toast('请输入 ADB 地址，例如 127.0.0.1:16384'); return; }
  if(!/^[A-Za-z0-9_.:-]+$/.test(v)){ toast('ADB 地址格式不对，例如 127.0.0.1:16384'); return; }
  if($('adbCurrent')) $('adbCurrent').value = v;
  useAdb(v);
  toast('已应用 ADB：' + v);
}
function copyText(text){
  if(!text) return;
  const done = () => toast('已复制：' + text);
  if(navigator.clipboard && navigator.clipboard.writeText){
    navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
  } else fallbackCopy(text, done);
}
function fallbackCopy(text, done){
  const ta = document.createElement('textarea');
  ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
  document.body.appendChild(ta); ta.select();
  try { document.execCommand('copy'); done(); } catch(e) { toast('复制失败，请手动选择'); }
  document.body.removeChild(ta);
}
function copyAdbField(){
  const v = $('adbCurrent') ? $('adbCurrent').value : '';
  if(v) copyText(v); else toast('当前没有 ADB 地址');
}
function selectAdbField(){
  if($('adbCurrent')){ $('adbCurrent').focus(); $('adbCurrent').select(); }
}
let updateInfo = null;
async function checkUpdate(){
  updateInfo = null;
  if($('updateModal')) $('updateModal').classList.add('show');
  if($('updateMeta')) $('updateMeta').textContent = '正在检查远程版本…';
  if($('updateNotes')) $('updateNotes').textContent = '';
  if($('updateApplyBtn')){ $('updateApplyBtn').disabled = true; $('updateApplyBtn').textContent = '立即更新'; }
  try {
    const data = await api('/api/update/check');
    updateInfo = data;
    const latest = data.latest || data.version || 'unknown';
    if($('updateMeta')) $('updateMeta').textContent = '当前版本 ' + (data.current || '—') + '  ·  最新版本 ' + latest;
    if($('updateNotes')) $('updateNotes').textContent = data.notes || '（没有更新说明）';
    if(data.has_update && data.url && $('updateApplyBtn')) $('updateApplyBtn').disabled = false;
    if(!data.has_update && $('updateNotes')) $('updateNotes').textContent = '当前已经是最新版本。\n' + (data.notes || '');
  } catch(e) {
    if($('updateMeta')) $('updateMeta').textContent = '检查失败';
    if($('updateNotes')) $('updateNotes').textContent = e.message + '\n\n可以双击文件夹里的“检查更新.bat”，或把 update.zip 放到程序目录后更新。';
  }
}
function closeUpdate(){ if($('updateModal')) $('updateModal').classList.remove('show'); }
async function applyLocalUpdate(){
  if(running){ toast('请先停止当前任务再更新', 5000); return; }
  if(!confirm('将安装程序目录中的 update.zip，保留配置和日志，继续吗？')) return;
  const btn = $('updateLocalBtn');
  if(btn){ btn.disabled = true; btn.textContent = '安装中…'; }
  try {
    const r = await api('/api/update/local', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
    if($('updateMeta')) $('updateMeta').textContent = '本地更新完成，版本 ' + (r.version || '未知');
    if($('updateNotes')) $('updateNotes').textContent = '请关闭控制台，然后重新启动小助手。';
    toast('本地更新完成，请重启小助手', 6000);
  } catch(e){
    if($('updateNotes')) $('updateNotes').textContent = e.message + '\n\n请把下载的 update_vX.zip 改名为 update.zip，放到程序目录后重试。';
    if(btn){ btn.disabled = false; btn.textContent = '本地 update.zip'; }
  }
}

async function applyUpdate(){
  if(!updateInfo || !updateInfo.url) return;
  if(running){ toast('请先停止当前任务再更新', 5000); return; }
  if(!confirm('更新会替换程序文件，但保留配置和日志。更新完成后需要关闭并重新启动小助手，继续吗？')) return;
  const btn = $('updateApplyBtn');
  if(btn){ btn.disabled = true; btn.textContent = '正在更新…'; }
  if($('updateMeta')) $('updateMeta').textContent = '正在下载并安装更新，请不要关闭窗口…';
  try {
    const r = await api('/api/update/apply', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({url:updateInfo.url, sha256:updateInfo.sha256 || ''})});
    if($('updateMeta')) $('updateMeta').textContent = '更新完成，版本 ' + (r.version || updateInfo.version) + '。';
    if($('updateNotes')) $('updateNotes').textContent = '请关闭控制台窗口，然后重新双击“启动小助手.bat”使用新版本。配置、日志和 ADB 设置已保留。';
    toast('更新完成，请重启小助手', 6000);
  } catch(e) {
    if($('updateMeta')) $('updateMeta').textContent = '更新失败';
    const page = updateInfo && (updateInfo.release_url || updateInfo.url);
    if($('updateNotes')) $('updateNotes').textContent = e.message + (page ? '\n\n可打开 Release 页面手动下载：\n' + page : '');
    if(btn){ btn.disabled = false; btn.textContent = '立即更新'; }
  }
}
async function shutdownPanel(){
  if(!confirm('关闭小助手会同时停止脚本，确定吗？')) return;
  try { await api('/api/shutdown', {method:'POST'}); toast('控制台已关闭'); }
  catch(e){}
}
function resetLog(){
  logLines = []; logOffset = 0;
  if($('logFull')) $('logFull').textContent = '';
  if($('overviewLog')) $('overviewLog').textContent = '等待运行…';
  if($('logCount')) $('logCount').textContent = '0';
}
function filteredLogLines(){
  const el = currentPage === 'logs' ? $('logFilterPage') : $('logFilter');
  const q = el ? el.value.trim().toLowerCase() : '';
  return q ? logLines.filter(line => String(line).toLowerCase().includes(q)) : logLines;
}
function rebuildLogDisplay(){
  const block = filteredLogLines().join('\n');
  for(const id of ['overviewLog', 'logFull']){
    const el = $(id);
    if(!el) continue;
    el.textContent = block || (logLines.length ? '没有匹配的日志' : '等待运行…');
    if(logAutoScroll) el.scrollTop = el.scrollHeight;
  }
  if($('logCount')) $('logCount').textContent = filteredLogLines().length + ' 行';
}
function applyLogFilter(){ rebuildLogDisplay(); }
function appendLog(lines){
  if(!lines || !lines.length) return;
  logLines = logLines.concat(lines);
  if(logLines.length > 5000) logLines = logLines.slice(-5000);
  rebuildLogDisplay();
}
function toggleLogScroll(){
  logAutoScroll = !logAutoScroll;
  if($('scrollBtn')) $('scrollBtn').textContent = '自动滚动：' + (logAutoScroll ? '开' : '关');
  if(logAutoScroll){
    for(const id of ['overviewLog', 'logFull']){ const el = $(id); if(el) el.scrollTop = el.scrollHeight; }
  }
}
function fmtElapsed(sec){
  sec = Math.max(0, sec|0);
  const h = String(Math.floor(sec/3600)).padStart(2,'0');
  const m = String(Math.floor((sec%3600)/60)).padStart(2,'0');
  const s = String(sec%60).padStart(2,'0');
  return h+':'+m+':'+s;
}
function updateState(r){
  latestState = r;
  running = !!r.running;
  const status = r.status || (running ? '运行中' : '空闲');
  const contribution = (r.contribution === null || r.contribution === undefined) ? '—' : r.contribution;
  const taskNames = {
    treasure: '禁地兑换', soul: '魂道挑战', wending: '问鼎挑战',
    daixing: '代行司', month_card: '每日月卡', hunpo: '魂魄兑换', scheduler: '统一调度'
  };
  const taskName = taskNames[r.task] || '—';
  const elapsed = fmtElapsed(r.elapsed || 0);

  if($('status')) $('status').textContent = status;
  if($('heroStatus')) $('heroStatus').textContent = status;
  if($('dot')) $('dot').className = 'dot' + (running ? ' on' : (status.indexOf('异常') === 0 ? ' err' : ''));
  document.querySelectorAll('.task-start').forEach(b=>{ b.disabled = running; });
  document.querySelectorAll('.task-stop').forEach(b=>{ b.disabled = !running; });
  for(const key of (r.disabled_combos || [])){
    const cb = document.querySelector('[data-combo-key="'+key+'"]');
    if(cb) cb.checked = false;
  }

  if($('schedulerState')) $('schedulerState').textContent = status;
  if($('overviewStatus')) $('overviewStatus').textContent = status;
  if($('overviewTask')) $('overviewTask').textContent = taskName;
  if($('overviewElapsed')) $('overviewElapsed').textContent = elapsed;
  if($('overviewExchanges')) $('overviewExchanges').textContent = r.exchanges || 0;
  if($('overviewChallenges')) $('overviewChallenges').textContent = r.challenges || 0;
  if($('overviewContribution')) $('overviewContribution').textContent = contribution;

  const makeTask = (prefix, task, active) => {
    const item = $(prefix);
    const badge = $(prefix + 'Status');
    const progress = $(prefix + 'Progress');
    if(item) item.classList.toggle('running', active && running);
    if(badge){
      badge.textContent = active ? status : (running ? '等待' : (r.task === task ? '已停止' : '待运行'));
      badge.classList.toggle('running', active && running);
    }
    if(progress){
      if(active) progress.textContent = r.progress || '启动中…';
      else if(!running && r.task === task) progress.textContent = r.progress || '已停止';
      else progress.textContent = '等待开始';
    }
  };
  makeTask('taskTreasure', 'treasure', r.task === 'treasure');
  makeTask('taskSoul', 'soul', r.task === 'soul');
  makeTask('taskWending', 'wending', r.task === 'wending');
  if($('mWendingChallenges')) $('mWendingChallenges').textContent = (r.task === 'wending' ? (r.challenges || 0) : 0);
  if($('mWendingBuys')) $('mWendingBuys').textContent = r.wending_buys || 0;
  if($('mWendingStatus')) $('mWendingStatus').textContent = (r.task === 'wending' ? status : '空闲');
  if($('wendingProgress')) $('wendingProgress').textContent = (r.task === 'wending' ? (r.progress || '启动中…') : '等待开始');

  if($('mExchanges')) $('mExchanges').textContent = r.exchanges || 0;
  if($('mRefreshes')) $('mRefreshes').textContent = r.refreshes || 0;
  if($('mElapsed')) $('mElapsed').textContent = elapsed;
  if($('mContribution')) $('mContribution').textContent = contribution;
  if($('mContributionTarget')){
    const targetContribution = r.target_contribution || 0;
    $('mContributionTarget').textContent = targetContribution > 0 ? ('目标 ' + targetContribution) : '未设置目标';
  }
  if($('progress')) $('progress').textContent = r.progress || '等待开始';
  if($('mSoulChallenges')){
    const onSoul = r.task === 'soul';
    $('mSoulChallenges').textContent = onSoul ? (r.challenges || 0) : 0;
    $('mSoulTask').textContent = onSoul ? '魂道' : '—';
    $('mSoulStatus').textContent = onSoul ? status : '空闲';
    $('soulProgress').textContent = onSoul ? (r.progress || '等待开始') : '等待开始';
  }
  if($('daixingProgress')){
    $('daixingProgress').textContent = r.task === 'daixing'
      ? (r.progress || (running ? '运行中…' : '等待开始')) : '等待开始';
  }
  if($('heroCombo')){
    const combo = (r.combo && r.combo !== '—') ? r.combo.split(' top=')[0] : '';
    $('heroCombo').textContent = combo ? ('当前组合：' + combo) : (running ? '等待组合…' : '等待开始');
  }
  if(wasRunning && !running) notifyDone(status);
  wasRunning = running;
  renderSchedulerBoard(schedulerTasks, r);
}

function escapeHtml(value){
  return String(value == null ? '' : value).replace(/[&<>"']/g, ch => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  }[ch]));
}

function renderSchedulerBoard(tasks, state){
  const runningNow = !!(state && state.running);
  const task = state ? state.task : '';
  const subtask = state ? (state.current_subtask || '') : '';
  const labels = {};
  (tasks || []).forEach(t => labels[t.name] = t.label || t.name);
  const pageByTask = {
    treasure: 'settings', soul_road: 'soul', wending: 'wending',
    daixing: 'daixing', month_card: 'month', hunpo: 'exchange'
  };
  const runningBox = $('schedRunning');
  const queueBox = $('schedQueue');
  const waitingBox = $('schedWaiting');
  if(runningBox){
    if(runningNow){
      const name = labels[subtask] || subtask || (task === 'scheduler' ? '调度器运行中' : (labels[task] || task || '运行中'));
      runningBox.innerHTML = '<div class="sched-task sched-running"><strong>' + escapeHtml(name) + '</strong><span class="sched-badge on">运行中</span></div>';
    } else {
      runningBox.innerHTML = '<div class="sched-empty">空闲</div>';
    }
  }
  // ALAS-style split: tasks whose cooldown elapsed are pending, tasks still
  // cooling down are waiting.  The old code treated every enabled task as
  // queued and used "waiting" for disabled tasks, which made the board
  // misleading during a scheduler run.
  const enabled = (tasks || []).filter(t => t.enabled);
  const activeModule = (runningNow && task === 'scheduler') ? subtask : '';
  const queued = [];
  const waiting = [];
  enabled.forEach(t => {
    if(activeModule && t.name === activeModule) return;
    const st = schedulerStatus[t.name] || {};
    if((st.remaining || 0) > 0) waiting.push(t);
    else queued.push(t);
  });
  queued.sort((a, b) => (b.priority || 0) - (a.priority || 0));
  waiting.sort((a, b) => ((schedulerStatus[a.name] || {}).remaining || 0) - ((schedulerStatus[b.name] || {}).remaining || 0));
  if(queueBox){
    queueBox.innerHTML = !enabled.length ? '<div class="sched-empty">未选择任务</div>' : (!queued.length ? '<div class="sched-empty">暂无到期任务</div>' : queued.map(t => {
      return '<div class="sched-task"><div class="sched-task-main"><strong>' + escapeHtml(t.label || t.name) +
        '</strong><small>优先级 P' + escapeHtml(t.priority || 0) + '</small></div>' +
        '<button class="btn ghost mini sched-settings" onclick="switchPageByName(\'' +
        (pageByTask[t.name] || 'settings') + '\')">设置</button></div>';
    }).join(''));
  }
  if(waitingBox){
    waitingBox.innerHTML = waiting.length ? waiting.map(t =>
      '<div class="sched-task"><strong>' + escapeHtml(t.label || t.name) + '</strong><span>冷却 ' +
      Math.max(1, Math.ceil(((schedulerStatus[t.name] || {}).remaining || 0) / 60)) + ' 分钟</span></div>'
    ).join('') : '<div class="sched-empty">—</div>';
  }
}
async function poll(){
  clearTimeout(pollTimer);
  try {
    const r = await api('/api/state?offset=' + logOffset);
    updateState(r);
    if(r.dropped > logOffset){ resetLog(); logOffset = r.dropped; }
    appendLog(r.lines);
    logOffset = r.total;
    refreshSchedulerStatus().catch(()=>{});
  } catch(e){}
  pollTimer = setTimeout(poll, 650);
}
loadConfig().then(()=>{
  const page = (location.hash || '').replace('#', '');
  if(page && document.getElementById('page-' + page)) switchPage(page, null);
});
</script>
</body>
</html>
"""
