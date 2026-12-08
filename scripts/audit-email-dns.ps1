param(
  [string]$CohortPath='data/email-origin-quality-20261120/public-evidence-frozen-people.json',
  [string]$OutputPath='data/email-origin-quality-20261120/dns-results.json'
)
$ErrorActionPreference='Stop'
$dnsCohort=Get-Content -LiteralPath $CohortPath -Raw -Encoding utf8 | ConvertFrom-Json
if(@($dnsCohort).Count -ne 20){throw 'Expected the frozen20-address cohort.'}
$dnsDomains=@($dnsCohort | ForEach-Object {($_.individual_email -split '@')[-1].ToLowerInvariant()} | Sort-Object -Unique)
if($dnsDomains.Count -gt 20 -or @($dnsDomains | Where-Object {$_ -notmatch '^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}$'}).Count){throw 'Invalid or unbounded frozen email domains.'}
$dnsCache=@{};$dnsQueries=[Collections.Generic.List[object]]::new()
$dnsClock=[Diagnostics.Stopwatch]::StartNew()
function Invoke-BoundedDns([string]$RecordName,[string]$RecordType){
  $dnsKey=$RecordName.ToLowerInvariant()+'|'+$RecordType
  if($dnsCache.ContainsKey($dnsKey)){return $dnsCache[$dnsKey]}
  if($dnsQueries.Count -ge 64 -or $dnsClock.Elapsed.TotalSeconds -gt 150){
    return @{name=$RecordName;type=$RecordType;status='not_checked_budget';answers=@();checked_at=[DateTimeOffset]::UtcNow.ToString('o')}
  }
  $dnsEntry=@{name=$RecordName;type=$RecordType;status='unknown';answers=@();checked_at=[DateTimeOffset]::UtcNow.ToString('o')}
  try {
    $dnsRecords=@(Resolve-DnsName -Name $RecordName -Type $RecordType -DnsOnly -NoHostsFile -QuickTimeout -ErrorAction Stop)
    foreach($dnsRecord in $dnsRecords){
      $dnsValue=@{name=[string]$dnsRecord.Name;record_type=[string]$dnsRecord.Type;ttl=$dnsRecord.TTL}
      if($dnsRecord.PSObject.Properties['NameExchange']){$dnsValue.exchange=[string]$dnsRecord.NameExchange;$dnsValue.preference=$dnsRecord.Preference}
      if($dnsRecord.PSObject.Properties['IPAddress']){$dnsValue.address=[string]$dnsRecord.IPAddress}
      if($dnsRecord.PSObject.Properties['NameHost']){$dnsValue.alias=[string]$dnsRecord.NameHost}
      $dnsEntry.answers+=,$dnsValue
    }
    $dnsEntry.status=if(@($dnsEntry.answers | Where-Object {$_.record_type -eq $RecordType}).Count){'answer'}else{'no_data'}
  } catch {
    $dnsEntry.error_id=[string]$_.FullyQualifiedErrorId
    $dnsEntry.error=[string]$_.Exception.Message
    $dnsEntry.status=if($dnsEntry.error_id -match 'NAME_ERROR|9003'){'nxdomain'}elseif($dnsEntry.error_id -match 'NO_RECORDS|9501'){'no_data'}else{'temporary_or_resolver_error'}
  }
  $dnsQueries.Add($dnsEntry);$dnsCache[$dnsKey]=$dnsEntry
  return $dnsEntry
}
$dnsResults=[Collections.Generic.List[object]]::new()
foreach($dnsDomain in $dnsDomains){
  $dnsMx=Invoke-BoundedDns $dnsDomain 'MX'
  $dnsExchanges=@($dnsMx.answers | Where-Object {$_.record_type -eq 'MX'} | Sort-Object preference,exchange)
  $dnsResult=@{domain=$dnsDomain;mx_query=$dnsMx;mx_hosts=@();domain_address_queries=@();mailbox_verified=$false;deliverability_tested=$false}
  if(@($dnsExchanges | Where-Object {$_.exchange -in @('.','') -and $_.preference -eq 0}).Count){$dnsResult.status='null_mx_no_mail_service'}
  elseif($dnsExchanges.Count){
    foreach($dnsMxHost in @($dnsExchanges | Select-Object -First 3)){
      $dnsHost=$dnsMxHost.exchange.TrimEnd('.')
      $dnsResult.mx_hosts+=,@{host=$dnsHost;preference=$dnsMxHost.preference;address_queries=@((Invoke-BoundedDns $dnsHost 'A'),(Invoke-BoundedDns $dnsHost 'AAAA'))}
    }
    $dnsHasAddress=@($dnsResult.mx_hosts | ForEach-Object {$_.address_queries} | ForEach-Object {$_.answers} | Where-Object {$_.record_type -in @('A','AAAA') -and $_.address}).Count -gt 0
    $dnsAllDefinitive=@($dnsResult.mx_hosts | ForEach-Object {$_.address_queries} | Where-Object {$_.status -notin @('answer','no_data','nxdomain')}).Count -eq 0
    $dnsResult.status=if($dnsHasAddress){'mx_with_resolving_host'}elseif($dnsAllDefinitive -and $dnsExchanges.Count -le 3){'mx_hosts_without_address'}else{'uncertain_dns_check_incomplete'}
    $dnsResult.mx_hosts_total=$dnsExchanges.Count;$dnsResult.mx_hosts_checked=$dnsResult.mx_hosts.Count
  }
  elseif($dnsMx.status -eq 'nxdomain'){$dnsResult.status='domain_nxdomain'}
  elseif($dnsMx.status -eq 'no_data'){
    $dnsResult.domain_address_queries=@((Invoke-BoundedDns $dnsDomain 'A'),(Invoke-BoundedDns $dnsDomain 'AAAA'))
    $dnsHasAddress=@($dnsResult.domain_address_queries | ForEach-Object {$_.answers} | Where-Object {$_.record_type -in @('A','AAAA') -and $_.address}).Count -gt 0
    $dnsUncertain=@($dnsResult.domain_address_queries | Where-Object {$_.status -notin @('answer','no_data','nxdomain')}).Count -gt 0
    $dnsResult.status=if($dnsHasAddress){'implicit_mx_address_only'}elseif($dnsUncertain){'uncertain_dns_check_incomplete'}else{'no_mx_or_address'}
  }else{$dnsResult.status='uncertain_dns_check_incomplete'}
  $dnsResults.Add($dnsResult)
}
$dnsReport=@{
  created_at=[DateTimeOffset]::UtcNow.ToString('o');cohort_sha256=(Get-FileHash -LiteralPath $CohortPath -Algorithm SHA256).Hash.ToLowerInvariant()
  scope='DNS only for exact frozen mail domains and up to3 advertised MX hosts per domain; OS resolver, no SMTP, connection or recipient probe.'
  domains=@($dnsResults);query_count=$dnsQueries.Count;query_limit=64;elapsed_seconds=[Math]::Round($dnsClock.Elapsed.TotalSeconds,3);elapsed_limit_seconds=150
  all_queries=@($dnsQueries);real_emails_sent=0;mailbox_verified=$false;deliverability_tested=$false
  limitations=@('DNS records can change. MX/host addresses indicate domain routing configuration only.','No mailbox existence, recipient acceptance, inbox delivery, catch-all, SPF/DKIM/DMARC compliance or marketing permission is verified.','At most3 MX hosts checked per domain. No guessed DKIM selectors or outbound verification provider used.')
}
$dnsReport | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $OutputPath -Encoding utf8
$dnsResults | ForEach-Object {[pscustomobject]@{domain=$_.domain;status=$_.status;mx_hosts_checked=$_.mx_hosts_checked}} | Format-Table -AutoSize
