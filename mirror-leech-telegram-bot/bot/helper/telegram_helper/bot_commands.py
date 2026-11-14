from ...core.config_manager import Config

i = Config.CMD_SUFFIX

class BotCommands:
    StartCommand = f"start{i}"
    MirrorCommand = [f"mirror{i}", f"m{i}"]
    QbMirrorCommand = [f"qbmirror{i}", f"qm{i}"]
    JdMirrorCommand = [f"jdmirror{i}", f"jm{i}"]
    YtdlCommand = [f"ytdl{i}", f"y{i}"]
    GallerydlCommand = [f"gallerydl{i}", f"gdl{i}"]
    CoomdlCommand = [f"coomdl{i}", f"cdl{i}", f"coom{i}"]
    NzbMirrorCommand = [f"nzbmirror{i}", f"nm{i}"]
    LeechCommand = [f"leech{i}", f"l{i}"]
    QbLeechCommand = [f"qbleech{i}", f"ql{i}"]
    JdLeechCommand = [f"jdleech{i}", f"jl{i}"]
    YtdlLeechCommand = [f"ytdlleech{i}", f"yl{i}"]
    GallerydlLeechCommand = [f"gallerydlleech{i}", f"gdlleech{i}"]
    CoomdlLeechCommand = [f"coomdlleech{i}", f"cdlleech{i}", f"coomleech{i}"]
    CoomdlResumeCommand = [f"coomresume{i}", f"cdlresume{i}", f"coomres{i}"]
    CoomdlCheckCommand = [f"coomcheck{i}", f"cdlcheck{i}"]
    NzbLeechCommand = [f"nzbleech{i}", f"nl{i}"]
    CloneCommand = f"clone{i}"
    CountCommand = f"count{i}"
    DeleteCommand = f"del{i}"
    CancelTaskCommand = [f"cancel{i}", f"c{i}"]
    CancelAllCommand = f"cancelall{i}"
    ForceStartCommand = [f"forcestart{i}", f"fs{i}"]
    ListCommand = f"list{i}"
    SearchCommand = f"search{i}"
    StatusCommand = f"status{i}"
    UsersCommand = f"users{i}"
    AuthorizeCommand = f"auth{i}"
    UnAuthorizeCommand = f"unauth{i}"
    AddSudoCommand = f"addsudo{i}"
    RmSudoCommand = f"rmsudo{i}"
    PingCommand = f"ping{i}"
    HealthCommand = f"health{i}"
    RestartCommand = f"restart{i}"
    StatsCommand = f"stats{i}"
    HelpCommand = f"help{i}"
    LogCommand = f"log{i}"
    ShellCommand = f"shell{i}"
    AExecCommand = f"aexec{i}"
    ExecCommand = f"exec{i}"
    ClearLocalsCommand = f"clearlocals{i}"
    BotSetCommand = [f"bsetting{i}", f"bs{i}"]
    UserSetCommand = [f"usetting{i}", f"us{i}"]
    SelectCommand = f"sel{i}"
    RssCommand = f"rss{i}"
    NzbSearchCommand = f"nzbsearch{i}"
    JellyfinCommand = [f"jellyfin{i}", f"jf{i}"]
    JfLeechCommand = [f"jfleech{i}", f"jfl{i}", f"jleech{i}"]
    JfMirrorCommand = [f"jfmirror{i}", f"jfm{i}"]
    MegaPreviewCommand = [f"megapreview{i}", f"mp{i}", f"preview{i}"]
    GdPreviewCommand = [f"gdpreview{i}", f"drivepreview{i}"]
    TipCommand = [f"tip{i}", f"tips{i}", f"linktip{i}"]
    MegaSetCommand = [f"megaset{i}", f"setmega{i}"]
    MegaStatusCommand = f"megastatus{i}"
    DriveSetCommand = [f"driveset{i}", f"setdrive{i}"]
    DriveStatusCommand = [f"drivestatus{i}", f"gdstatus{i}"]
    GdMirrorCommand = [f"gdmirror{i}", f"gmirror{i}"]
    MegaMirrorCommand = [f"megamirror{i}", f"mmirror{i}"]
    FileSearchCommand = [f"filesearch{i}", f"find{i}", f"gdsearch{i}"]
    MegaSearchCommand = [f"megasearch{i}", f"msearch{i}", f"megafind{i}"]
    StorageCommand = [f"storage{i}", f"disk{i}"]
    CleanupCommand = f"cleanup{i}"
    BackupCommand = f"backup{i}"
    HistoryCommand = f"history{i}"
    JfManageCommand = [f"jfmanage{i}", f"jfdelete{i}", f"clearmedia{i}"]
    BatchStatusCommand = [f"batchstatus{i}", f"bstatus{i}", f"queue{i}"]
    CancelBatchCommand = [f"cancelbatch{i}", f"cbatch{i}"]
    CancelAllBatchCommand = [
        f"cancelallbatch{i}",
        f"cball{i}",
        f"cancelbatches{i}",
        f"cbatchall{i}",
    ]
    PauseBatchCommand = [f"pausebatch{i}", f"pbatch{i}"]
    ResumeBatchCommand = [f"resumebatch{i}", f"rbatch{i}"]
    RetryBatchCommand = [f"retrybatch{i}", f"rfailed{i}", f"retryfailed{i}"]
    PauseAllBatchCommand = [f"pauseallbatch{i}", f"pauseallb{i}", f"pball{i}"]
    ResumeAllBatchCommand = [f"resumeallbatch{i}", f"resumeallb{i}", f"rball{i}"]
    SetDumpCommand = [f"setdump{i}", f"dumpchat{i}", f"dump{i}"]
    SpeedtestCommand = [f"speedtest{i}", f"spt{i}", f"speed{i}"]

