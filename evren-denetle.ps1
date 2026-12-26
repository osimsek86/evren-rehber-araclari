function evren-denetle {
  param([string]$Model, [string]$Adres, [string]$Dosya)
  if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') { return 'Bu bilgisayarda PowerShell betikleri engelli, curl.exe ile deneyin.' }
  Set-StrictMode -Off
  $Sunucu = 'https://evren-llmapi.ssyz.org.tr'
  $Yenisi = @{ 'deepseek-v4-flash' = 'deepseek-v4.1-flash'; 'mimo-v2.6-pro' = 'deepseek-v4.1-flash'; 'glm-5.3' = 'deepseek-v4.1-flash'; 'gemma-4-31b' = 'gemma-4-26b-moe' }
  $Emekli = @($Yenisi.Keys)
  $Adimlar = '', 'Anahtar', 'Adres', 'Anahtar geçerli mi', 'Kullanım şartları', 'Model adı', 'Kota', 'Yoğunluk', 'Küçük istek', 'Ayar dosyaları'
  $Durumlar = @{ T = 'TAMAM', 'Green'; H = 'HATA', 'Red'; D = 'DİKKAT', 'Yellow'; A = 'ATLANDI', 'DarkGray' }
  $Dosyalar = '.claude\settings.json', '.claude\settings.local.json', '.claude-evren\settings.json', '.config\opencode\opencode.json',
    '.config\opencode\opencode.jsonc', '.local\share\opencode\auth.json', '.opencode\opencode.json', 'opencode.json', 'opencode.jsonc'
  $AnahtarDeseni = 'evren_[A-Za-z0-9_\-]{20,}'
  $Klasor = (Get-Location).ProviderPath
  $utf8 = New-Object Text.UTF8Encoding $false
  $ansi = [Text.Encoding]::Default
  $harfler = [string[]][char[]](0xE7, 0x11F, 0x131, 0xF6, 0x15F, 0xFC, 0xC7, 0x11E, 0x130, 0xD6, 0x15E, 0xDC, 0xE2)
  $sonra = 'Birkaç dakika sonra yeniden deneyin.'
  $ilk = @{}

  function Metin([string]$m) {
    foreach ($h in $harfler) { $m = $m.Replace($ansi.GetString($utf8.GetBytes($h)), $h) }
    $m = $m -creplace 'evren_[A-Za-z0-9_\-]{12,}', '<anahtar>'
    foreach ($y in $Klasor, $env:USERPROFILE | Sort-Object Length -Descending) { $m = $m.Replace("$y\", $(if ($y -eq $env:USERPROFILE) { '%USERPROFILE%\' } else { '.\' })) }
    $m
  }

  function Soyle([string]$m, $renk) { if ($renk) { Write-Host (Metin $m) -ForegroundColor $renk } else { Write-Host (Metin $m) } }

  function Yaz([int]$no, [string]$durum, [string]$metin, [string]$yap, [switch]$Devam) {
    $d, $renk = $Durumlar[$durum]
    Write-Host $(if ($Devam) { ' ' * 23 } else { '{0}. {1,-20}' -f $no, (Metin $Adimlar[$no]) }) -NoNewline
    Write-Host ('{0,-8} ' -f (Metin $d)) -NoNewline -ForegroundColor $renk
    Write-Host (Metin $metin)
    if ($yap) { Write-Host ((' ' * 23) + (Metin $yap)) -ForegroundColor $renk }
    if (-not $ilk[$durum] -and ($durum -eq 'H' -or (1, 2, 5, 9) -contains $no)) { $ilk[$durum] = $no, $metin, $yap }
  }

  function Iste([string]$yontem, [string]$yol, [string]$anahtar, $govde) {
    $s = @{ Kod = 0 }
    $saat = Get-Date
    try {
      $i = [Net.WebRequest]::Create($Sunucu + $yol)
      $i.Method = $yontem
      $i.Timeout = 90000
      $i.AllowAutoRedirect = $false
      if ($anahtar) { $i.Headers['Authorization'] = 'Bearer ' + $anahtar }
      if ($govde) {
        $b = $utf8.GetBytes(($govde | ConvertTo-Json -Compress -Depth 6))
        $i.ContentType = 'application/json; charset=utf-8'
        $g = $i.GetRequestStream()
        $g.Write($b, 0, $b.Length)
        $g.Close()
      }
      $c = $i.GetResponse()
    } catch {
      $h = $_.Exception
      while ($h -isnot [Net.WebException] -and $h.InnerException) { $h = $h.InnerException }
      $c = $h.Response
      $s.Ag = [string]$h.Status
    }
    if ($c) {
      $s.Kod = [int]$c.StatusCode
      $s.Bekle = $c.Headers['Retry-After']
      $o = New-Object IO.StreamReader($c.GetResponseStream(), $utf8)
      try { $s.Json = $o.ReadToEnd() | ConvertFrom-Json } catch { }
      $o.Close()
    }
    $e = $s.Json.error
    $s.Hata = if ($e.code) { "$($s.Kod) $($e.code), $($e.message)".TrimEnd('.') } elseif ($s.Kod) { "$($s.Kod), gelen cevap JSON değil" } else { $s.Ag }
    $s.Sure = ((Get-Date) - $saat).TotalSeconds
    $s
  }

  function Sohbet([string]$model, [int]$sinir, $ek) {
    $g = @{ model = $model; max_tokens = $sinir; messages = @(@{ role = 'user'; content = 'Merhaba' }) }
    if ($ek) { $g += $ek }
    Iste POST '/v1/chat/completions' $anahtar $g
  }

  function EmekliBak([string]$ad) {
    if ($onayli -and (Sohbet $ad 1).Kod -eq 404) { 'H', "$ad emekli bir model adı, artık çalışmıyor.", "Yerine $($Yenisi[$ad]) yazın." }
    else { 'D', "$ad emekli bir model adı.", "1 Ocak 2027'de kapanacağı duyuruldu, yerine $($Yenisi[$ad]) yazın." }
  }

  function AnahtarBak([string]$ham) {
    $sorun = @()
    $x = $ham.Trim()
    if ($x -cne $ham) { $sorun += $(if ($ham -cmatch '[\r\n]\s*$') { 'sonunda satır sonu var' } else { 'başında ya da sonunda boşluk var' }) }
    $y = $x -creplace '^[Bb]earer\s+|^["''`\u2018-\u201D]+|["''`\u2018-\u201D]+$', ''
    if ($y -cne $x) { $sorun += 'çevresinde tırnak ya da Bearer sözcüğü var' }
    $z = $y -creplace '[^\x21-\x7E]', ''
    if ($z -cne $y) { $sorun += 'içinde boşluk, Türkçe harf ya da görünmeyen karakter var' }
    $tur = if (-not $z) { 'bos' } elseif ($z -cmatch '^evren_llm_[\w\-]{20,}$') { 'llm' } elseif ($z -cne $y) { 'bozuk' } elseif ($z -cmatch '^evren_llm') { 'yarim' } elseif ($z -cmatch "^$AnahtarDeseni$") { 'platform' } else { 'yabanci' }
    @{ Temiz = $z; Tur = $tur; Sorun = $sorun; Agir = $z -cne $x }
  }

  function AdresBak([string]$a, [string]$ad) {
    $a = $a.Trim(' "''')
    $u = $a -as [Uri]
    if (-not $u.IsAbsoluteUri -or $u.Scheme -cnotmatch '^https?$') { return 'H', 'https:// ile başlamalı.' }
    $yol = $u.AbsolutePath.TrimEnd('/')
    if ($u.Host -eq 'evren.ssyz.org.tr') { 'H', 'Bu web sitesinin adresi. API orada değil, 405 ya da bir HTML sayfası döner.' }
    elseif ($u.Host -eq 'api.ssyz.org.tr') { 'H', 'Bu veri seti ve model işlerinin adresi. LLM orada değil, 404 döner.' }
    elseif ($u.Authority -ne ([Uri]$Sunucu).Authority) { 'H', 'Bu EVREN''in LLM adresi değil.' }
    elseif ($u.Scheme -ceq 'http') { 'H', 'https yazın, http ile 308 ya da 401 döner.' }
    elseif ($yol -cmatch '/v1/v1') { 'H', '/v1 iki kez yazılmış, 404 döner.' }
    elseif ($ad -cmatch 'ANTHROPIC|anthropic') { if ($yol) { 'H', "Sondaki $yol fazla, Claude Code /v1/messages yolunu kendisi ekliyor. 404 döner." } }
    elseif (-not $yol) { if ($ad) { 'H', 'Sonunda /v1 yok, 404 döner.' } else { 'D', 'Sonunda /v1 yok. Claude Code için doğru, öteki programlar için /v1 ekleyin.' } }
    elseif ($ad -notmatch 'base' -and $a -cmatch '/v1/((chat/)?completions|messages|responses)$') { if (-not $ad) { 'D', 'Bu tam adres. "Base URL" soran programda 404 döner.' } }
    elseif ($yol -cne '/v1') { 'H', 'Sonu yanlış, /v1 ile bitmeli. 404 döner.' }
  }

  function Oku([string]$yol) {
    $m = ''
    try {
      $f = [IO.File]::Open([IO.Path]::Combine($Klasor, $yol), 'Open', 'Read', 'ReadWrite, Delete')
      if ($f.Length -lt 64MB) { $m = (New-Object IO.StreamReader($f, $utf8)).ReadToEnd() }
      $f.Close()
    } catch { }
    $m
  }

  Soyle ("`nEVREN LLM API denetimi, {0:dd.MM.yyyy HH.mm}" -f (Get-Date)) Cyan
  Soyle "Anahtarınız ekrana yazılmaz, yalnız EVREN'in LLM adresine gider. Hiçbir ayar değişmez.`n"

  $aday = @()
  $kaynak = @()
  if ($Dosya) {
    $m = Oku $Dosya
    if ($m.Trim() -cmatch '\s' -and $m -cmatch $AnahtarDeseni) { $m = $Matches[0] }
    $aday += @{ Yer = "$(Split-Path $Dosya -Leaf) dosyasından okudum"; Deger = $m; Secilen = $true }
  }
  foreach ($kapsam in 'Process', 'User') {
    $m = ''
    foreach ($e in ([Environment]::GetEnvironmentVariables($kapsam).GetEnumerator() | Sort-Object { $_.Key -notmatch '^EVREN' }, Key)) {
      if ($e.Key -notmatch '^(EVREN_|ANTHROPIC_|OPENAI_|CLAUDE_CODE_SUBAGENT)' -or ($kapsam -eq 'User' -and $e.Value -ceq [Environment]::GetEnvironmentVariable($e.Key))) { continue }
      $m += '{0}="{1}"{2}' -f $e.Key, $e.Value, "`n"
      if ($e.Key -match 'KEY|TOKEN' -and ($e.Key -match '^EVREN' -or $e.Value -cmatch 'evren_')) { $aday += @{ Yer = "$($e.Key) değişkeninden okudum$(if ($kapsam -eq 'User') { ', bu pencere onu henüz görmüyor' })"; Deger = $e.Value } }
    }
    if ($m) { $kaynak += @{ Ad = 'ortam değişkenleri'; Metin = $m } }
  }
  $yollar = @($Dosyalar | ForEach-Object { Join-Path ($env:USERPROFILE, $Klasor) $_ })
  $yollar += (Get-ChildItem (Join-Path $env:USERPROFILE '.cline\data') -Filter *.json -Recurse -Depth 1 -ErrorAction Ignore).FullName
  $yollar += "$env:APPDATA\Code\User\globalStorage\state.vscdb"
  foreach ($y in ($yollar | Select-Object -Unique)) {
    $m = Oku $y
    if ($m -notmatch 'ssyz\.org\.tr|evren_|deepseek-v4-flash|mimo-v2\.6-pro') { continue }
    $kaynak += @{ Ad = $y; Metin = $m }
    if ($y -notlike '*.vscdb') { foreach ($e in [regex]::Matches($m, $AnahtarDeseni)) { $aday += @{ Yer = "$y dosyasından okudum"; Deger = $e.Value } } }
  }

  if (-not [Console]::IsInputRedirected) {
    try { $Host.UI.RawUI.FlushInputBuffer() } catch { }
    while (-not (@($aday.Deger) -cnotmatch '^evren_(?!llm)')) {
      $m = (New-Object Net.NetworkCredential('', (Read-Host (Metin 'LLM anahtarını yapıştırıp Enter''a basın, ekranda yıldız görünür') -AsSecureString))).Password
      if ($m -cmatch '^\x16') { Soyle 'Ctrl+V burada yapıştırmadı, farenin sağ tuşuyla yapıştırın.' Yellow }
      else { if ($m) { $aday = @(@{ Yer = 'sizden aldım'; Deger = $m }) + $aday }; break }
    }
    if (-not $Adres) { $Adres = Read-Host (Metin 'Programınıza yazdığınız adres, bilmiyorsanız Enter') }
    if (-not $Model) { $Model = Read-Host (Metin 'Programınıza yazdığınız model adı, bilmiyorsanız Enter') }
    Write-Host ''
  }

  $anahtar = ''
  if (-not $aday) { Yaz 1 H 'Anahtar bulamadım.' 'evren-denetle yazıp yeniden başlatın, sorunca LLM anahtarınızı yapıştırın.' }
  else {
    foreach ($k in $aday) { $k.Bak = AnahtarBak $k.Deger }
    $k = @($aday | Where-Object { $_.Secilen }) + @($aday | Where-Object { $_.Bak.Tur -eq 'llm' }) + $aday | Select-Object -First 1
    $a = $k.Bak
    $soz = (@($k.Yer) + $a.Sorun) -join ', '
    if ($a.Tur -eq 'llm') {
      $anahtar = $a.Temiz
      if ($a.Agir) { Yaz 1 H "$soz." 'Fazlasını silin. Kalan adımları temiz haliyle denedim.' }
      elseif ($a.Sorun) { Yaz 1 D "$soz." 'Silin. Python gibi bazı programlar böyle bir anahtarla isteği hiç göndermiyor.' }
      else { Yaz 1 T $soz }
    } else {
      $ne, $yap = @{
        platform = ', ama bu bir LLM anahtarı değil.', 'API Anahtarları sayfasında "LLM Çıkarım" sınıfında bir anahtar açın, evren_llm_ ile başlar.'
        bozuk = '.', 'Anahtarı elle yazmayın, API Anahtarları sayfasından kopyalayın.'
        yarim = ', anahtar yarım kalmış.', 'Anahtarı baştan sona yeniden kopyalayın.'
        bos = ', içi boş ya da dosya yok.', 'LLM anahtarınızı yazın.'
        yabanci = ', EVREN anahtarına benzemiyor.', 'Örnekteki yazı kalmış ya da başka bir hizmetin anahtarı olabilir.'
      }[$a.Tur]
      Yaz 1 H ($soz + $ne) $yap
    }
  }

  $y = Iste GET '/healthz'
  $acik = [bool]$y.Json
  $durum, $metin = if ($Adres) { AdresBak $Adres }
  if (-not $acik) {
    $ne = if ($y.Ag -ceq 'NameResolutionFailure') { 'Sunucunun adı çözülemedi, internet ya da DNS sorunu.' } elseif ($y.Ag -cmatch 'Trust|Secure') { 'Güvenli bağlantı kurulamadı. Bilgisayarın tarihine, antivirüse ve kurum ağına bakın.' } else { "Sunucuya ulaşamadım ($($y.Hata))." }
    Yaz 2 H $ne 'Telefonunuzun internetiyle deneyin. Orada çalışıyorsa sorun ağınızda ya da güvenlik duvarında.'
  }
  elseif ($metin) { Yaz 2 $durum $metin "Doğrusu $Sunucu/v1. Kalan adımları bununla denedim." }
  else { Yaz 2 T ('sunucuya ulaştım, {0:N1} sn' -f $y.Sure) }

  $onayli = $false
  if (-not $acik -or -not $anahtar) { Yaz 3 A 'Önce yukarıdaki hatayı düzeltin.' }
  else {
    $y = Iste GET '/v1/terms/status' $anahtar
    if ($y.Kod -eq 200) {
      Yaz 3 T 'sunucu anahtarı tanıdı'
      $onayli = $y.Json.accepted
      if (-not $onayli) { Yaz 4 H 'Onaylanmamış, istekler 403 terms_not_accepted döner.' 'Sitede "Test Alanı"nı açıp anahtarı yapıştırın, çıkan şartları onaylayın.' }
    }
    elseif ($y.Kod -ne 401) { Yaz 3 H "Beklemediğim cevap, $($y.Hata)." $sonra }
    else { Yaz 3 H "Sunucu tanımadı ($($y.Hata))." $(if ($anahtar.Length -ne 53) { "Yanlış kopyalanmış olabilir, LLM anahtarı 53 karakter, sizinki $($anahtar.Length)." } else { 'Silinmiş ya da süresi dolmuş olabilir, yeni bir "LLM Çıkarım" anahtarı açın.' }) }
  }

  $sohbet = @()
  if ($onayli) {
    Yaz 4 T 'onaylı'
    $dene = 'auto'
    $m = $Model.Trim(' "''') -creplace '\[1m\]$', ''
    $y = Iste GET '/v1/models' $anahtar
    $liste = @($y.Json.data | Where-Object { $_.task -cmatch 'chat' })
    $sohbet = @($liste.id)
    if (-not $sohbet) { Yaz 5 H "Listeyi alamadım, $($y.Hata)." $sonra }
    elseif (-not $m) { Yaz 5 T 'ad vermediniz, auto ile deneyeceğim' }
    elseif ($sohbet -ccontains $m) { $dene = $m; Yaz 5 T "$m listede" }
    elseif ($Emekli -contains $m) { $dene = $Yenisi[$m]; $e = EmekliBak $m; Yaz 5 $e[0] $e[1] $e[2] }
    else {
      $y = Sohbet $m 1
      $e = $y.Json.error
      $oneri = @(@($sohbet | Where-Object { $_ -eq $m }) + $e.evren.suggested_models | Where-Object { $_ -ne 'auto' -and $sohbet -ccontains $_ } | Select-Object -Unique)
      $r = $y.Json.usage.evren.resolved_model
      if ($r -and -not $m.Contains($r)) { $dene = $r; Yaz 5 D "$m emekli bir model adı, isteği $r alıyor." "Yerine $r yazın." }
      elseif ((200, 402, 429, 503) -contains $y.Kod) { $dene = $m; Yaz 5 T "$m sunucunun tanıdığı bir ad" }
      elseif ($e.code -cne 'model_not_found') { Yaz 5 H "$m ile istek geçmedi, $($y.Hata)." 'Başka bir model seçin ya da anahtarın izinli modellerine bakın.' }
      else {
        $ne = 'Olanlar: '
        if ($oneri) { $dene = $oneri[0]; $ne = 'Şunu mu yazacaktınız: ' } else { $oneri = $sohbet }
        Yaz 5 H "$m diye bir model yok, 404 model_not_found döner." ($ne + ($oneri -join ', '))
      }
    }

    $q = (Iste GET "/v1/quota?model=$dene" $anahtar).Json
    $kalan = $q.daily_remaining_tokens
    $yenile = 'Yenilenme saati {0:HH.mm}.' -f [DateTime]::UtcNow.Date.AddDays(1).ToLocalTime()
    if ($null -eq $kalan) { Yaz 6 D 'Kalan kotayı okuyamadım.' }
    elseif ($kalan -le 0) { Yaz 6 H 'Bugünkü token kotanız bitmiş, istekler 429 döner.' $yenile }
    elseif ('warn', 'critical' -ccontains $q.level) { Yaz 6 D ('Son {0} dakikalık token sınırınızın %{1:N0} kadarı dolu.' -f $q.window_minutes, (100 * $q.usage_ratio)) 'Birkaç dakika bekleyin.' }
    else { Yaz 6 T ('bugün {0:N1} milyon token kaldı. {1}' -f ($kalan / 1e6), $yenile) }
    if ($q.remaining_cr -and [double]$q.remaining_cr -lt 1) { Yaz 6 D 'Krediniz 1 CR''nin altında, yetmeyen istek 402 döner.' -Devam }
    $n = $q.concurrent_requests
    $sinir = $q.concurrency_limit
    if ($q.fair_share_active) { Yaz 7 D "$dene yoğun, aynı anda en çok $($q.model_concurrency_limit) isteğiniz çalışır." "Fazlası 429 döner.$(if ($n) { " Şu an $n açık isteğiniz var." })" }
    elseif ($sinir -and $n -ge $sinir) { Yaz 7 D "Şu an $n açık isteğiniz var, sınır $sinir. Yenisi 429 döner." }
    elseif ($sinir) { Yaz 7 T "$dene yoğun değil, aynı anda $sinir istek açabilirsiniz." }

    $ek = if (($liste | Where-Object { $_.id -ceq $dene }).capabilities.thinking) { @{ thinking = $false } }
    for ($k = 1; $k -le 3; $k++) {
      $y = Sohbet $dene 40 $ek
      $kod = [string]$y.Json.error.code
      if ((429, 503) -notcontains $y.Kod -or $kod -cmatch 'token' -or $k -eq 3) { break }
      $bekle = if ($y.Bekle -cmatch '^\d{1,2}$') { [int]$y.Bekle } else { 15 }
      Yaz 8 D "$($y.Kod) $kod, $bekle sn bekleyip yeniden deniyorum" -Devam:($k -gt 1)
      Start-Sleep -Seconds $bekle
    }
    $son = @{ Devam = $k -gt 1 }
    if ($y.Kod -eq 200 -and $y.Json.choices) { Yaz 8 T ('{0} cevap verdi, {1:N1} sn' -f $dene, $y.Sure) @son }
    elseif ($kod -cmatch 'token|^rate') { Yaz 8 H "Geçmedi, $($y.Hata)." $(if ($kod -cmatch 'daily') { $yenile } else { 'Birkaç dakika bekleyin, uzun metni her istekte yeniden göndermeyin.' }) @son }
    elseif ($y.Kod -eq 429) { $mesgul = 'açık istekleriniz bitince yeniden deneyin.'; Yaz 8 D "Aynı anda çok isteğiniz açık (429 $kod)." 'Öteki programlarınızın istekleri bitince yeniden deneyin.' @son }
    elseif ($y.Kod -eq 503) {
      $mesgul = 'model şu an dolu.'
      $bos = @($sohbet | Where-Object { $_ -ne $dene -and (Iste GET "/v1/quota?model=$_" $anahtar).Json.fair_share_active -eq $false }) -join ', '
      Yaz 8 D "Model hâlâ dolu (503 $kod)." $(if ($bos) { "Başka bir model seçin, şu an yoğun olmayanlar: $bos" } else { $sonra }) @son
    }
    else { Yaz 8 H "Geçmedi, $($y.Hata)." $(if ($y.Kod -eq 402) { 'max_tokens değerini küçültün ya da Kredi Merkezi''ne bakın.' } elseif ($e = $y.Json.error.request_id) { "Sorun Panosu'na yazarken istek numarasını ekleyin: $e" } else { $sonra }) @son }
  }

  $bulgu = @()
  $denenen = @{ "$($a.Temiz)" = $true }
  foreach ($k in $kaynak) {
    $m = $k.Metin
    $ad = if ($k.Ad -like '*.vscdb') { 'VS Code kayıtları (Cline, eski değer de olabilir)' } else { $k.Ad }
    if ($k.Ad -like '*settings*.json') { try { $null = $m | ConvertFrom-Json } catch { if ($_.Exception -isnot [InvalidOperationException]) { $bulgu += , @('H', $ad, 'JSON olarak okunamıyor.', 'Eksik ya da fazla virgül, tırnak ve parantez arayın.') } } }
    foreach ($e in $Emekli) { if ($m -cmatch ('(?<![\w.\-])' + [regex]::Escape($e) + '(?![\w\-])')) { $o = EmekliBak $e; $bulgu += , @($o[0], $ad, $o[1], $o[2]) } }
    foreach ($e in [regex]::Matches($m, '(\w*(?:base|Base|BASE|api|Api|API)\w*)\\?["'']?\s*[:=]\s*\\?["'']?(https?:[\\/]+[\w.\-]*ssyz\.org\.tr[^\s"''<>,;)}\]]*)')) {
      $durum, $metin = AdresBak $e.Groups[2].Value.Replace('\', '') $e.Groups[1].Value
      if ($metin) { $bulgu += , @($durum, $ad, "$($e.Groups[1].Value) yanlış.", $metin) }
    }
    if ($sohbet -and $m -match 'evren-llmapi') {
      $desen = if ($k.Ad -like '*opencode.json*') { '"(?:[\w\-]+/)?((?:deepseek|glm|qwen|gemma|mimo)[\w.\-]*\d[\w.\-]*)"' } else { '(?:ANTHROPIC_\w*MODEL|SUBAGENT_MODEL|penAiModelId)"?\s*[:=]\s*"([^"\[]+)' }
      foreach ($e in ([regex]::Matches($m, $desen) | ForEach-Object { $_.Groups[1].Value } | Select-Object -Unique)) {
        if (($sohbet + $Emekli) -cnotcontains $e -and (Sohbet $e 1).Kod -eq 404) { $bulgu += , @($(if ($m -match 'ANTHROPIC_') { 'H' } else { 'D' }), $ad, "$e EVREN'de yok.", 'EVREN için yazıldıysa 404 döner, listeden bir ad yazın.') }
      }
    }
    if ($k.Ad -like '*.vscdb') { continue }
    foreach ($e in [regex]::Matches($m, $AnahtarDeseni).Value) {
      if ($denenen[$e]) { continue }
      $denenen[$e] = $true
      if ($e -cnotmatch '^evren_llm_') { if ($m -cnotmatch "EVREN_\w+=`"$e") { $bulgu += , @('D', $ad, 'LLM anahtarı olmayan bir EVREN anahtarı var.', 'LLM için kullanılıyorsa evren_llm_ ile başlayanla değiştirin.') } }
      elseif ($acik -and (Iste GET '/v1/terms/status' $e).Kod -eq 401) { $bulgu += , @('H', $ad, 'buradaki anahtarı sunucu tanımadı (401).', 'Çalışan anahtarla değiştirin.') }
    }
  }
  if (-not $bulgu) { Yaz 9 T $(if ($kaynak) { 'yanlış adres ya da emekli model adı görmedim' } else { 'Claude Code, opencode ve Cline''da EVREN ayarı yok' }) }
  for ($k = 0; $k -lt $bulgu.Count; $k++) {
    $durum, $ad, $metin, $yap = $bulgu[$k]
    Yaz 9 $(if ($ad -like 'VS Code*') { 'D' } else { $durum }) "${ad}: $metin" $yap -Devam:($k -gt 0)
  }

  Write-Host ''
  if ($ilk.H) {
    Soyle "İlk takılan yer $($ilk.H[0]). adım, `"$($Adimlar[$ilk.H[0]])`"." Red
    $ilk.H[1, 2] | ForEach-Object { Soyle $_ }
  } else {
    Soyle $(if ($mesgul) { "Ayarlarınızda sorun yok, $mesgul" } else { 'Bağlantınız çalışıyor.' }) Green
    if ($ilk.D) { Soyle "Düzeltilecek bir şey var, $($ilk.D[0]). adım, `"$($Adimlar[$ilk.D[0]])`"." Yellow }
    Soyle "Programınıza yazılacak adres $Sunucu/v1, Claude Code için sonundaki /v1 olmadan."
  }
  Write-Host ''
}
evren-denetle @args