import pymysql.cursors
import time
import re

# =========================================================================
# ⚠️ 1. CONFIGURE DATABASE CONNECTION DETAILS HERE ⚠️
# =========================================================================
DB_CONFIG = {
    'host': 'srv1463.hstgr.io',      # Confirmed Hostinger Hostname
    'user': 'u933022259_oM0pC',      # Confirmed Database User
    'password': '0aRxQivRiG',       # Confirmed Database Password
    'database': 'u933022259_1Ic4x',  # Confirmed Database Name
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor
}

# =========================================================================
# 2. FILTER DEFINITION CONSTANTS
# =========================================================================
FILTER_META_KEY = '_custom_catalog_titles_filter'
FILTER_LABEL = 'Catalog Titles'
WP_PREFIX = 'wp' 

def slugify(text):
    """Converts a string to a URL-friendly slug."""
    text = text.lower()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[-\s]+', '-', text)
    return text.strip('-')

def connect_db():
    """Establishes and returns a database connection."""
    try:
        connection = pymysql.connect(**DB_CONFIG)
        return connection
    except Exception as e:
        print(f"❌ ERROR: Could not connect to database. Check DB_CONFIG. Error: {e}")
        return None

# -------------------------------------------------------------------------
# Step A: Define the Filter (Insert/Check into wp_wpf_meta_keys) - CORRECTED
# -------------------------------------------------------------------------
def create_meta_key(connection):
    """Checks if meta key exists, retrieves ID, or creates it."""
    try:
        with connection.cursor() as cursor:
            
            # 1. CHECK IF FILTER KEY ALREADY EXISTS (Prevents Duplicate Entry error 1062)
            select_query = f"""
            SELECT id FROM `{WP_PREFIX}_wpf_meta_keys` 
            WHERE meta_key = %s
            """
            cursor.execute(select_query, (FILTER_META_KEY,))
            result = cursor.fetchone()
            
            if result:
                new_id = result['id']
                print(f"⚠️ Step A: Filter key already exists. Retrieved ID: {new_id}")
                return new_id
                
            # --- 2. IF IT DOES NOT EXIST, INSERT IT (Using correct columns) ---
            PARENT_FILTER_ID = 1      
            STATUS_VAL = 1            
            META_MODE_VAL = 1         
            META_TYPE_VAL = 1         
            META_LIKE_VAL = 0         
            TAXONOMY_PLACEHOLDER = 'titles'

            insert_query = f"""
            INSERT INTO `{WP_PREFIX}_wpf_meta_keys` (meta_key, parent, meta_mode, meta_like, meta_type, status, taxonomy, added, updated)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), NOW());
            """
            
            cursor.execute(insert_query, (
                FILTER_META_KEY,
                PARENT_FILTER_ID,
                META_MODE_VAL,
                META_LIKE_VAL,
                META_TYPE_VAL,
                STATUS_VAL,
                TAXONOMY_PLACEHOLDER
            ))
            connection.commit()
            
            # Use cursor.lastrowid to get the integer ID
            new_id = cursor.lastrowid
            print(f"✅ Step A: Filter meta key '{FILTER_META_KEY}' created with ID: {new_id}")
            return new_id
            
    except Exception as e:
        print(f"❌ ERROR in Step A (create_meta_key): {e}")
        connection.rollback()
        return None

# -------------------------------------------------------------------------
# Step B: Get the Data (From wp_posts) - UNCHANGED
# -------------------------------------------------------------------------
def get_filter_data(connection):
    """Retrieves distinct post titles and their counts."""
    print("⏳ Step B: Retrieving distinct titles and counts from wp_posts...")
    try:
        with connection.cursor() as cursor:
            # Note: post_type = 'product' assumes a standard WooCommerce setup.
            select_query = f"""
            SELECT post_title, COUNT(ID) as post_count
            FROM `{WP_PREFIX}_posts`
            WHERE post_type = 'product' AND post_status = 'publish'
            GROUP BY post_title
            HAVING COUNT(ID) > 0;
            """
            cursor.execute(select_query)
            data = cursor.fetchall()
            print(f"✅ Step B: Retrieved {len(data)} distinct titles.")
            return data
            
    except Exception as e:
        print(f"❌ ERROR in Step B (get_filter_data): {e}")
        return []

# -------------------------------------------------------------------------
# Step C: Populate the Values (Insert into wp_wpf_meta_values) - FINAL FIX
# -------------------------------------------------------------------------
def insert_meta_values(connection, meta_key_id, data):
    """Inserts all distinct titles as filter values into wp_wpf_meta_values."""
    if not data or not meta_key_id:
        print("⚠️ Step C skipped: No data or meta key ID provided.")
        return

    print(f"⏳ Step C: Inserting {len(data)} filter values into wp_wpf_meta_values...")
    
    values_to_insert = []
    for row in data:
        title = row['post_title']
        
        # Mapping values to the CONFIRMED table columns: key_id, value, product_cnt
        values_to_insert.append((
            meta_key_id,         # Maps to 'key_id'
            title,               # Maps to 'value'
            row['post_count']    # Maps to 'product_cnt'
        ))

    insert_query = f"""
    INSERT INTO `{WP_PREFIX}_wpf_meta_values` 
        (key_id, value, product_cnt)
    VALUES (%s, %s, %s)
    """
    
    try:
        with connection.cursor() as cursor:
            cursor.executemany(insert_query, values_to_insert)
            connection.commit()
            print(f"✅ Step C: Successfully inserted {cursor.rowcount} filter values.")
            
    except Exception as e:
        print(f"❌ ERROR in Step C (insert_meta_values): {e}")
        connection.rollback()

# -------------------------------------------------------------------------
# MAIN EXECUTION
# -------------------------------------------------------------------------
def main():
    start_time = time.time()
    connection = connect_db()

    if not connection:
        return

    try:
        # 1. Step A: Create the filter definition (or retrieve ID)
        new_meta_key_id = create_meta_key(connection)

        if new_meta_key_id:
            # 2. Step B: Get the data from posts
            filter_data = get_filter_data(connection)
            
            # 3. Step C: Insert the values
            insert_meta_values(connection, new_meta_key_id, filter_data)
            
    finally:
        if connection:
            connection.close()
            print("\nDatabase connection closed.")
            
    end_time = time.time()
    print(f"\n✨ Task finished in {end_time - start_time:.2f} seconds.")


if __name__ == "__main__":
    main()