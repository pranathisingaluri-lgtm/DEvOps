import json
import logging
from optimization.waste_scanner import scan

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def main():
    logger.info("Starting Waste Scanner Pipeline...")
    
    # 1. Run the scan
    waste_items = scan()
    logger.info(f"Scan complete. Found {len(waste_items)} potential waste items.")
    
    if not waste_items:
        logger.info("No waste found! Your infrastructure is optimized!")
        return

    # 2. Analyze the findings
    total_waste_usd = 0.0
    provider_breakdown = {}
    
    for item in waste_items:
        usd = item.get("estimated_monthly_waste_usd", 0.0)
        provider = item.get("provider", "Unknown")
        total_waste_usd += usd
        
        if provider not in provider_breakdown:
            provider_breakdown[provider] = 0.0
        provider_breakdown[provider] += usd

    # 3. Generate summary report
    print("\n" + "="*50)
    print("☁️  CLOUD WASTE OPTIMIZATION REPORT ☁️")
    print("="*50)
    print(f"Total Estimated Monthly Waste: ${total_waste_usd:.2f}")
    print("-" * 50)
    print("Breakdown by Provider:")
    for prov, amt in provider_breakdown.items():
        print(f"  - {prov}: ${amt:.2f}")
    print("="*50 + "\n")
    
    # 4. Show actionable fix commands
    print("ACTION REQUIRED - To clean up the waste, run the following commands:\n")
    for item in waste_items:
        print(f"[{item['provider']}] {item['type']} ({item['region']}): ${item['estimated_monthly_waste_usd']:.2f}/mo")
        print(f"  Fix: {item['fix_command']}\n")

if __name__ == "__main__":
    main()
