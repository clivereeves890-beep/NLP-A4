# 从仓库根目录运行，让 Python 找到本地包。
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    # 转发全部参数，并保留 Python 的退出码。
    & python -X utf8 -m NLP_A4.agent @args
    $agentExitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

exit $agentExitCode
