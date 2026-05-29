with open('app/services/dart_agent.py', 'r') as f:
    lines = f.readlines()

new_lines = []
for i, line in enumerate(lines):
    new_lines.append(line)
    if 'client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)' in line:
        break

new_code = """
    # 3단계 독립 추출 병렬 실행
    tasks = []
    if csm_md: tasks.append(extract_csm_metrics(client, company_name, csm_md))
    else: tasks.append(asyncio.sleep(0, result={}))
    
    if pnl_md: tasks.append(extract_pnl_metrics(client, company_name, pnl_md))
    else: tasks.append(asyncio.sleep(0, result={}))
        
    if kics_md: tasks.append(extract_kics_metrics(client, company_name, kics_md))
    else: tasks.append(asyncio.sleep(0, result={}))

    results = await asyncio.gather(*tasks)
    csm_res = results[0]
    pnl_res = results[1]
    kics_res = results[2]
    
    logger.info(f"[{company_name}] CSM Reasoning: {csm_res.get('reasoning', 'N/A')}")
    logger.info(f"[{company_name}] PnL Reasoning: {pnl_res.get('reasoning', 'N/A')}")
    
    # 결과 통합
    final_metrics = {
        **csm_res,
        **pnl_res,
        **kics_res
    }
    # reasoning 필드들은 통합본에서 제거 (DB 저장용이 아님)
    final_metrics.pop("reasoning", None)
    
    return final_metrics
"""
with open('app/services/dart_agent.py', 'w') as f:
    f.writelines(new_lines)
    f.write(new_code)
