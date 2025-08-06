
import streamlit as st
import json
import os
from datetime import datetime

st.set_page_config(page_title="Schema Mapping Review", layout="wide")

def load_review_data():
    """Load pending reviews from file"""
    try:
        if os.path.exists("review_state.json"):
            with open("review_state.json", "r") as f:
                return json.load(f)
        return {"pending_reviews": [], "approved_mappings": [], "rejected_mappings": []}
    except Exception as e:
        st.error(f"Error loading review data: {e}")
        return {"pending_reviews": [], "approved_mappings": [], "rejected_mappings": []}

def save_review_data(data):
    """Save review data to file"""
    try:
        with open("review_state.json", "w") as f:
            json.dump(data, f, indent=2)
        return True
    except Exception as e:
        st.error(f"Error saving review data: {e}")
        return False

def main():
    st.title("🔍 Schema Mapping Review Interface")
    
    # Load data
    review_data = load_review_data()
    pending_reviews = review_data.get("pending_reviews", [])
    approved_mappings = review_data.get("approved_mappings", [])
    rejected_mappings = review_data.get("rejected_mappings", [])
    
    # Sidebar statistics
    st.sidebar.header("📊 Review Statistics")
    st.sidebar.metric("Pending Reviews", len(pending_reviews))
    st.sidebar.metric("Approved Mappings", len(approved_mappings))
    st.sidebar.metric("Rejected Mappings", len(rejected_mappings))
    
    if not pending_reviews:
        st.success("🎉 No mappings pending review!")
        
        # Show approved mappings
        if approved_mappings:
            st.header("✅ Approved Mappings")
            for i, mapping in enumerate(approved_mappings):
                with st.expander(f"Mapping {i+1}: {mapping.get('source_columns', [])} → {mapping.get('destination_table', 'N/A')}"):
                    st.json(mapping)
        
        return
    
    # Main review interface
    st.header(f"📋 Review Queue ({len(pending_reviews)} items)")
    
    # Select mapping to review
    if "current_review_index" not in st.session_state:
        st.session_state.current_review_index = 0
    
    current_index = st.session_state.current_review_index
    
    if current_index >= len(pending_reviews):
        st.session_state.current_review_index = 0
        current_index = 0
    
    if pending_reviews:
        current_mapping = pending_reviews[current_index]
        
        # Navigation
        col1, col2, col3 = st.columns([1, 2, 1])
        with col1:
            if st.button("⬅️ Previous") and current_index > 0:
                st.session_state.current_review_index -= 1
                st.rerun()
        
        with col2:
            st.write(f"Reviewing {current_index + 1} of {len(pending_reviews)}")
        
        with col3:
            if st.button("➡️ Next") and current_index < len(pending_reviews) - 1:
                st.session_state.current_review_index += 1
                st.rerun()
        
        # Display current mapping
        st.subheader(f"Mapping Review")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Source Information:**")
            st.write(f"• Source Columns: {current_mapping.get('source_columns', [])}")
            st.write(f"• Confidence: {current_mapping.get('confidence', 0.0):.2f}")
            
        with col2:
            st.write("**Proposed Mapping:**")
            st.write(f"• Destination Table: {current_mapping.get('destination_table', 'N/A')}")
            st.write(f"• Destination Columns: {current_mapping.get('destination_columns', [])}")
        
        st.write("**Rationale:**")
        st.write(current_mapping.get('rationale', 'No rationale provided'))
        
        # Column mappings
        if current_mapping.get('column_mappings'):
            st.write("**Column Mappings:**")
            for source_col, dest_col in current_mapping['column_mappings'].items():
                st.write(f"• {source_col} → {dest_col}")
        
        # Transform information
        if current_mapping.get('transform'):
            st.write("**Required Transform:**")
            st.write(current_mapping['transform'])
        
        # Review actions
        st.subheader("Review Actions")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("✅ Approve", type="primary", use_container_width=True):
                # Approve mapping
                approved_mapping = current_mapping.copy()
                approved_mapping['review_status'] = 'approved'
                approved_mapping['approved_at'] = datetime.now().isoformat()
                approved_mapping['approved_by'] = 'human_reviewer'
                
                approved_mappings.append(approved_mapping)
                pending_reviews.pop(current_index)
                
                # Save and refresh
                save_review_data({
                    "pending_reviews": pending_reviews,
                    "approved_mappings": approved_mappings,
                    "rejected_mappings": rejected_mappings
                })
                
                st.success("Mapping approved!")
                st.rerun()
        
        with col2:
            if st.button("❌ Reject", type="secondary", use_container_width=True):
                # Reject mapping
                rejected_mapping = current_mapping.copy()
                rejected_mapping['review_status'] = 'rejected'
                rejected_mapping['rejected_at'] = datetime.now().isoformat()
                rejected_mapping['rejected_by'] = 'human_reviewer'
                
                rejected_mappings.append(rejected_mapping)
                pending_reviews.pop(current_index)
                
                # Save and refresh
                save_review_data({
                    "pending_reviews": pending_reviews,
                    "approved_mappings": approved_mappings,
                    "rejected_mappings": rejected_mappings
                })
                
                st.warning("Mapping rejected!")
                st.rerun()
        
        with col3:
            if st.button("✏️ Edit", use_container_width=True):
                st.session_state.editing_mode = True
        
        # Edit mode
        if st.session_state.get('editing_mode', False):
            st.subheader("Edit Mapping")
            
            with st.form("edit_mapping_form"):
                new_dest_table = st.text_input("Destination Table", value=current_mapping.get('destination_table', ''))
                new_dest_columns = st.text_input("Destination Columns (comma-separated)", 
                                                value=', '.join(current_mapping.get('destination_columns', [])))
                new_transform = st.text_area("Transform", value=current_mapping.get('transform', '') or '')
                new_rationale = st.text_area("Rationale", value=current_mapping.get('rationale', ''))
                
                col1, col2 = st.columns(2)
                with col1:
                    if st.form_submit_button("💾 Save Changes", type="primary"):
                        # Update mapping
                        updated_mapping = current_mapping.copy()
                        updated_mapping['destination_table'] = new_dest_table
                        updated_mapping['destination_columns'] = [col.strip() for col in new_dest_columns.split(',') if col.strip()]
                        updated_mapping['transform'] = new_transform if new_transform else None
                        updated_mapping['rationale'] = new_rationale
                        updated_mapping['review_status'] = 'approved'
                        updated_mapping['approved_at'] = datetime.now().isoformat()
                        updated_mapping['approved_by'] = 'human_reviewer'
                        updated_mapping['manually_edited'] = True
                        
                        approved_mappings.append(updated_mapping)
                        pending_reviews.pop(current_index)
                        
                        # Save and refresh
                        save_review_data({
                            "pending_reviews": pending_reviews,
                            "approved_mappings": approved_mappings,
                            "rejected_mappings": rejected_mappings
                        })
                        
                        st.session_state.editing_mode = False
                        st.success("Mapping updated and approved!")
                        st.rerun()
                
                with col2:
                    if st.form_submit_button("❌ Cancel"):
                        st.session_state.editing_mode = False
                        st.rerun()

if __name__ == "__main__":
    main()
