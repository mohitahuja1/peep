#!/usr/bin/env python3
"""
Backfill script for Dubai Climate Dashboard
Fetches historical data for longer periods where API limits allow.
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
    """Configure logging for the backfill process."""
    
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('logs/backfill.log') if os.path.exists('logs') else logging.StreamHandler()
        ]
    )


async def main():
    """Main backfill execution."""
    
    parser = argparse.ArgumentParser(description='Dubai Climate Dashboard Historical Backfill')
    parser.add_argument('--start', type=str, required=True, help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end', type=str, help='End date (YYYY-MM-DD), default: yesterday')
    parser.add_argument('--config', type=str, default='configs/settings.yaml', help='Configuration file path') 
    parser.add_argument('--output-dir', type=str, default='data_store/backfill', help='Output directory for backfill files')
    parser.add_argument('--chunk-days', type=int, default=30, help='Number of days per chunk (to handle API limits)')
    parser.add_argument('--log-level', type=str, default='INFO', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'])
    parser.add_argument('--merge-main', action='store_true', help='Merge results into main dataset')
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging(args.log_level)
    logger = logging.getLogger(__name__)
    
    logger.info("🕒 Starting Dubai Climate Dashboard Backfill")
    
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
    start_date = datetime.strptime(args.start, '%Y-%m-%d').date()
    
    if args.end:
        end_date = datetime.strptime(args.end, '%Y-%m-%d').date()
    else:
        end_date = datetime.now(timezone.utc).date() - timedelta(days=1)  # Yesterday
    
    if start_date >= end_date:
        logger.error("❌ Start date must be before end date")
        return 1
    
    total_days = (end_date - start_date).days + 1
    logger.info(f"📅 Backfilling {total_days} days: {start_date} to {end_date}")
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Process in chunks to handle API rate limits
    chunk_days = args.chunk_days
    all_dataframes = []
    
    current_date = start_date
    chunk_num = 1
    
    while current_date <= end_date:
        chunk_end = min(current_date + timedelta(days=chunk_days - 1), end_date)
        
        logger.info(f"🔄 Processing chunk {chunk_num}: {current_date} to {chunk_end}")
        
        try:
            # Fetch data for this chunk
            df_chunk = await combine.fetch_all_data(
                current_date.strftime('%Y-%m-%d'),
                chunk_end.strftime('%Y-%m-%d'), 
                configs
            )
            
            if not df_chunk.empty:
                all_dataframes.append(df_chunk)
                
                # Save chunk to separate file
                chunk_filename = f"backfill_chunk_{chunk_num}_{current_date}_{chunk_end}.csv"
                chunk_path = os.path.join(args.output_dir, chunk_filename)
                df_chunk.to_csv(chunk_path, index=False)
                
                logger.info(f"✅ Chunk {chunk_num}: {len(df_chunk)} records saved to {chunk_filename}")
            else:
                logger.warning(f"⚠️ Chunk {chunk_num}: No data retrieved")
            
            # Add delay between chunks to respect API rate limits
            if current_date + timedelta(days=chunk_days) <= end_date:
                logger.info("⏱️ Waiting 30 seconds before next chunk...")
                await asyncio.sleep(30)
            
        except Exception as e:
            logger.error(f"❌ Error processing chunk {chunk_num}: {e}")
            # Continue with next chunk rather than failing entirely
        
        current_date += timedelta(days=chunk_days)
        chunk_num += 1
    
    # Combine all chunks
    if all_dataframes:
        logger.info("🔗 Combining all chunks...")
        combined_df = pd.concat(all_dataframes, ignore_index=True)
        combined_df = combined_df.sort_values('date').reset_index(drop=True)
        
        # Save combined backfill data
        backfill_filename = f"backfill_complete_{start_date}_{end_date}.csv" 
        backfill_path = os.path.join(args.output_dir, backfill_filename)
        combined_df.to_csv(backfill_path, index=False)
        
        logger.info(f"💾 Combined backfill saved: {backfill_filename}")
        logger.info(f"📊 Total records: {len(combined_df)}")
        logger.info(f"📅 Date range: {combined_df['date'].min()} to {combined_df['date'].max()}")
        
        # Merge with main dataset if requested
        if args.merge_main:
            await _merge_with_main_dataset(combined_df, configs)
        
        # Validate final dataset
        policy_config = configs.get('realtime_policy', {})
        validation_results = combine.validate_realtime(combined_df, policy_config)
        
        validation_path = os.path.join(args.output_dir, 'backfill_validation.json')
        await combine.save_validation_report(validation_results, validation_path)
        
        logger.info("🎉 Backfill completed successfully!")
        return 0
        
    else:
        logger.error("❌ No data retrieved in any chunk")
        return 1


async def _merge_with_main_dataset(backfill_df, configs):
    """Merge backfill data with main dataset, avoiding duplicates."""
    
    logger = logging.getLogger(__name__)
    
    try:
        main_dataset_path = 'data_store/dubai_daily_emissions.csv'
        
        # Load existing main dataset if it exists
        if os.path.exists(main_dataset_path):
            logger.info("🔗 Merging with existing main dataset...")
            
            import pandas as pd
            main_df = pd.read_csv(main_dataset_path)
            main_df['date'] = pd.to_datetime(main_df['date']).dt.date
            
            # Remove overlapping dates from main dataset
            backfill_dates = set(backfill_df['date'])
            main_df_filtered = main_df[~main_df['date'].isin(backfill_dates)]
            
            # Combine datasets
            merged_df = pd.concat([main_df_filtered, backfill_df], ignore_index=True)
            merged_df = merged_df.sort_values('date').reset_index(drop=True)
            
            # Save merged dataset
            backup_path = f"{main_dataset_path}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            os.rename(main_dataset_path, backup_path)
            logger.info(f"📦 Backed up original dataset to {backup_path}")
            
            merged_df.to_csv(main_dataset_path, index=False)
            logger.info(f"✅ Merged dataset saved: {len(merged_df)} total records")
            
        else:
            # No existing dataset, backfill becomes the main dataset
            backfill_df.to_csv(main_dataset_path, index=False)
            logger.info(f"✅ Backfill data saved as new main dataset")
            
    except Exception as e:
        logger.error(f"❌ Error merging with main dataset: {e}")


if __name__ == "__main__":
    import pandas as pd  # Import here to avoid issues in other contexts
    exit_code = asyncio.run(main())
    sys.exit(exit_code)