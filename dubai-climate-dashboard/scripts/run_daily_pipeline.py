#!/usr/bin/env python3
"""
Daily pipeline script for Dubai Climate Dashboard
Fetches data from all modules, combines, validates, and saves to CSV.
"""

import asyncio
import argparse
import os
import sys
from datetime import datetime, timezone, timedelta
import yaml
import logging
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from data import combine
from dotenv import load_dotenv

def setup_logging(log_level: str = "INFO") -> None:
    """Configure logging for the pipeline."""
    
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('logs/pipeline.log') if os.path.exists('logs') else logging.StreamHandler()
        ]
    )


async def main():
    """Main pipeline execution."""
    
    parser = argparse.ArgumentParser(description='Dubai Climate Dashboard Daily Pipeline')
    parser.add_argument('--start', type=str, help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end', type=str, help='End date (YYYY-MM-DD)')
    parser.add_argument('--config', type=str, default='configs/settings.yaml', help='Configuration file path')
    parser.add_argument('--output', type=str, default='data_store/dubai_daily_emissions.csv', help='Output CSV path')
    parser.add_argument('--log-level', type=str, default='INFO', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'])
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging(args.log_level)
    logger = logging.getLogger(__name__)
    
    logger.info("🚀 Starting Dubai Climate Dashboard Pipeline")
    
    # Load environment variables
    load_dotenv('configs/.env')
    
    # Load configuration
    try:
        with open(args.config, 'r') as f:
            configs = yaml.safe_load(f)
        logger.info(f"✅ Loaded configuration from {args.config}")
    except Exception as e:
        logger.error(f"❌ Error loading configuration: {e}")
        return 1
    
    # Determine date range
    if args.start and args.end:
        start_date = args.start
        end_date = args.end
    else:
        # Default: last 7 days
        end_date = datetime.now(timezone.utc).date().strftime('%Y-%m-%d')
        start_date = (datetime.now(timezone.utc).date() - timedelta(days=7)).strftime('%Y-%m-%d')
    
    logger.info(f"📅 Processing date range: {start_date} to {end_date}")
    
    try:
        # Fetch all data
        logger.info("🔍 Fetching data from all modules...")
        df = await combine.fetch_all_data(start_date, end_date, configs)
        
        if df.empty:
            logger.warning("⚠️ No data retrieved from any modules")
            return 1
        
        logger.info(f"✅ Combined dataset: {len(df)} records, {len(df.columns)} columns")
        
        # Validate real-time policy
        logger.info("🔍 Validating real-time policy compliance...")
        policy_config = configs.get('realtime_policy', {})
        validation_results = combine.validate_realtime(df, policy_config)
        
        # Log validation summary
        status = validation_results.get('status', 'unknown')
        if status == 'ok':
            logger.info("✅ All data complies with real-time policy")
        elif status == 'policy_violations':
            logger.warning("⚠️ Some policy violations detected")
            domains = validation_results.get('domains', {})
            for domain, result in domains.items():
                violations = result.get('violations', [])
                if violations:
                    logger.warning(f"  {domain}: {', '.join(violations)}")
        else:
            logger.warning(f"⚠️ Validation status: {status}")
        
        # Create output directories
        os.makedirs(os.path.dirname(args.output), exist_ok=True)
        validation_path = os.path.join(os.path.dirname(args.output), 'validation.json')
        
        # Save validation report
        await combine.save_validation_report(validation_results, validation_path)
        
        # Save dataset
        df.to_csv(args.output, index=False)
        logger.info(f"💾 Saved dataset to {args.output}")
        
        # Log summary statistics
        logger.info("📊 Dataset Summary:")
        logger.info(f"  📅 Date range: {df['date'].min()} to {df['date'].max()}")
        logger.info(f"  📏 Records: {len(df)}")
        
        # Count direct vs derived data
        method_counts = {}
        for col in df.columns:
            if col.endswith('_method'):
                domain = col.replace('_method', '')
                methods = df[col].value_counts()
                method_counts[domain] = methods.to_dict()
        
        if method_counts:
            logger.info("  🔍 Data methods by domain:")
            for domain, methods in method_counts.items():
                method_str = ", ".join([f"{method}: {count}" for method, count in methods.items()])
                logger.info(f"    {domain}: {method_str}")
        
        # Archive old files if needed
        archive_days = configs.get('pipeline', {}).get('archive_days', 365)
        _archive_old_files(args.output, archive_days)
        
        logger.info("🎉 Pipeline completed successfully!")
        return 0
        
    except Exception as e:
        logger.error(f"❌ Pipeline failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return 1


def _archive_old_files(output_path: str, archive_days: int) -> None:
    """Archive old CSV files to keep directory clean."""
    
    try:
        output_dir = os.path.dirname(output_path)
        archive_dir = os.path.join(output_dir, 'archive')
        
        cutoff_date = datetime.now() - timedelta(days=archive_days)
        
        for filename in os.listdir(output_dir):
            if filename.endswith('.csv') and filename != os.path.basename(output_path):
                file_path = os.path.join(output_dir, filename)
                file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                
                if file_time < cutoff_date:
                    # Move to archive
                    os.makedirs(archive_dir, exist_ok=True)
                    archive_path = os.path.join(archive_dir, filename)
                    os.rename(file_path, archive_path)
                    logging.info(f"📦 Archived old file: {filename}")
                    
    except Exception as e:
        logging.warning(f"⚠️ Error during archiving: {e}")


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)