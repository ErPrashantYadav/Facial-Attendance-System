"""
Database Reset Script
Clears all employee and attendance records to start fresh
"""

import mysql.connector
from database import get_db_connection

def reset_database():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        print("=" * 50)
        print("DATABASE RESET - CLEARING ALL RECORDS")
        print("=" * 50)
        
        # Delete all attendance records
        print("\n1. Deleting all attendance records...")
        cursor.execute("DELETE FROM attendance")
        deleted_attendance = cursor.rowcount
        print(f"   ✓ Deleted {deleted_attendance} attendance records")
        
        # Delete all employee records
        print("\n2. Deleting all employee records...")
        cursor.execute("DELETE FROM employee")
        deleted_employees = cursor.rowcount
        print(f"   ✓ Deleted {deleted_employees} employee records")
        
        # Keep admin user but you can reset it if needed
        print("\n3. Admin user status:")
        cursor.execute("SELECT COUNT(*) as count FROM admin")
        admin_count = cursor.fetchone()[0]
        print(f"   ✓ Admin user retained: {admin_count} record(s)")
        
        conn.commit()
        
        print("\n" + "=" * 50)
        print("DATABASE RESET COMPLETED SUCCESSFULLY!")
        print("=" * 50)
        print("\nYou can now:")
        print("1. Add new employees")
        print("2. Capture their face samples")
        print("3. Train the model")
        print("4. Start fresh attendance tracking\n")
        
        conn.close()
        return True
        
    except mysql.connector.Error as err:
        print(f"\n ERROR: {err}")
        return False

if __name__ == "__main__":
    confirm = input("  WARNING: This will DELETE ALL employee and attendance records!\n")
    confirm = input("Type 'YES' to confirm: ")
    
    if confirm.upper() == "YES":
        reset_database()
    else:
        print("Reset cancelled.")
