$path = "D:\KidneyCareAI\frontend\src\App.jsx"
$content = [System.IO.File]::ReadAllText($path)

$start = $content.IndexOf('<div className="ocr-intro">')
$end = $content.IndexOf('{!ocrFile ? (', $start)

if ($start -lt 0 -or $end -lt 0) {
    throw "OCR markers not found. File unchanged."
}

$newBanner = '<div className="ocr-studio-banner"><div className="ocr-studio-content"><span className="ocr-studio-kicker">KIDNEYCARE AI | DOCUMENT INTELLIGENCE</span><h2>Medical Report<br /><span>Intelligence Studio</span></h2><p>Transform medical PDF reports into clear, readable digital text using intelligent document extraction.</p><div className="ocr-studio-features"><span><FileText size={15} /> PDF extraction</span><span><Sparkles size={15} /> OCR technology</span><span><ShieldCheck size={15} /> Page-wise results</span></div></div><div className="ocr-studio-visual"><div className="ocr-studio-orbit"></div><div className="ocr-studio-document"><FileText size={48} /><div className="ocr-document-line"></div><div className="ocr-document-line short"></div><div className="ocr-document-line"></div><div className="ocr-document-scan"><Sparkles size={18} /></div></div><span className="ocr-studio-tag">AI POWERED</span></div></div>'

$content = $content.Substring(0, $start) + $newBanner + $content.Substring($end)

[System.IO.File]::WriteAllText($path, $content, [System.Text.UTF8Encoding]::new($false))

Write-Host "OCR banner replacement completed."

