import requests
import sys
import json
from datetime import datetime

class FoodHubAPITester:
    def __init__(self, base_url="https://foodhub-mern.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.restaurant_ids = []
        self.order_id = None

    def run_test(self, name, method, endpoint, expected_status, data=None, params=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}" if not endpoint.startswith('http') else endpoint
        headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, params=params)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    if isinstance(response_data, list):
                        print(f"   Response: List with {len(response_data)} items")
                    elif isinstance(response_data, dict):
                        print(f"   Response keys: {list(response_data.keys())}")
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   Error: {error_data}")
                except:
                    print(f"   Error: {response.text}")
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_health_check(self):
        """Test API health check"""
        success, response = self.run_test(
            "API Health Check",
            "GET",
            "",
            200
        )
        return success

    def test_get_restaurants(self):
        """Test getting all restaurants"""
        success, response = self.run_test(
            "Get All Restaurants",
            "GET",
            "restaurants",
            200
        )
        if success and isinstance(response, list):
            self.restaurant_ids = [r.get('id') for r in response if r.get('id')]
            print(f"   Found {len(response)} restaurants")
            for restaurant in response[:2]:  # Show first 2
                print(f"   - {restaurant.get('name')} ({restaurant.get('cuisine_type')})")
        return success

    def test_get_restaurant_by_id(self):
        """Test getting a specific restaurant"""
        if not self.restaurant_ids:
            print("❌ No restaurant IDs available for testing")
            return False
            
        restaurant_id = self.restaurant_ids[0]
        success, response = self.run_test(
            f"Get Restaurant by ID",
            "GET",
            f"restaurants/{restaurant_id}",
            200
        )
        if success:
            print(f"   Restaurant: {response.get('name')}")
        return success

    def test_get_restaurant_menu(self):
        """Test getting restaurant menu"""
        if not self.restaurant_ids:
            print("❌ No restaurant IDs available for testing")
            return False
            
        restaurant_id = self.restaurant_ids[0]
        success, response = self.run_test(
            f"Get Restaurant Menu",
            "GET",
            f"restaurants/{restaurant_id}/menu",
            200
        )
        if success and isinstance(response, list):
            print(f"   Found {len(response)} menu items")
            for item in response[:2]:  # Show first 2
                print(f"   - {item.get('name')}: ${item.get('price')}")
        return success

    def test_search_restaurants(self):
        """Test restaurant search"""
        success, response = self.run_test(
            "Search Restaurants",
            "GET",
            "search/restaurants",
            200,
            params={"q": "Italian"}
        )
        if success and isinstance(response, list):
            print(f"   Found {len(response)} restaurants matching 'Italian'")
        return success

    def test_get_cuisines(self):
        """Test getting available cuisines"""
        success, response = self.run_test(
            "Get Cuisines",
            "GET",
            "cuisines",
            200
        )
        if success and isinstance(response, list):
            print(f"   Found {len(response)} cuisine types")
            cuisines = [c.get('name') for c in response[:5]]
            print(f"   Cuisines: {', '.join(cuisines)}")
        return success

    def test_filter_by_cuisine(self):
        """Test filtering restaurants by cuisine"""
        success, response = self.run_test(
            "Filter by Cuisine",
            "GET",
            "restaurants",
            200,
            params={"cuisine": "Italian"}
        )
        if success and isinstance(response, list):
            print(f"   Found {len(response)} Italian restaurants")
        return success

    def test_create_order(self):
        """Test creating an order"""
        if not self.restaurant_ids:
            print("❌ No restaurant IDs available for testing")
            return False

        # First get a restaurant and its menu
        restaurant_id = self.restaurant_ids[0]
        restaurant_success, restaurant_data = self.run_test(
            "Get Restaurant for Order",
            "GET",
            f"restaurants/{restaurant_id}",
            200
        )
        
        if not restaurant_success:
            return False

        menu_success, menu_data = self.run_test(
            "Get Menu for Order",
            "GET",
            f"restaurants/{restaurant_id}/menu",
            200
        )
        
        if not menu_success or not menu_data:
            return False

        # Create order with first menu item
        menu_item = menu_data[0]
        order_data = {
            "user_name": "Test User",
            "user_email": "test@example.com",
            "user_phone": "+1234567890",
            "restaurant_id": restaurant_id,
            "restaurant_name": restaurant_data.get('name'),
            "items": [{
                "menu_item_id": menu_item.get('id'),
                "quantity": 2,
                "price": menu_item.get('price'),
                "name": menu_item.get('name')
            }],
            "subtotal": menu_item.get('price') * 2,
            "delivery_fee": restaurant_data.get('delivery_fee', 2.99),
            "total": (menu_item.get('price') * 2) + restaurant_data.get('delivery_fee', 2.99),
            "delivery_address": "123 Test Street, Test City",
            "estimated_delivery": "30-45 mins"
        }

        success, response = self.run_test(
            "Create Order",
            "POST",
            "orders",
            200,
            data=order_data
        )
        
        if success:
            self.order_id = response.get('id')
            print(f"   Order ID: {self.order_id}")
            print(f"   Total: ${response.get('total')}")
        return success

    def test_get_order(self):
        """Test getting an order by ID"""
        if not self.order_id:
            print("❌ No order ID available for testing")
            return False

        success, response = self.run_test(
            "Get Order by ID",
            "GET",
            f"orders/{self.order_id}",
            200
        )
        
        if success:
            print(f"   Order Status: {response.get('status')}")
            print(f"   Items: {len(response.get('items', []))}")
        return success

    def test_invalid_endpoints(self):
        """Test invalid endpoints return proper errors"""
        print(f"\n🔍 Testing Invalid Endpoints...")
        
        # Test invalid restaurant ID
        success1, _ = self.run_test(
            "Invalid Restaurant ID",
            "GET",
            "restaurants/invalid-id",
            404
        )
        
        # Test invalid order ID
        success2, _ = self.run_test(
            "Invalid Order ID",
            "GET",
            "orders/invalid-id",
            404
        )
        
        return success1 and success2

def main():
    print("🚀 Starting FoodHub API Tests")
    print("=" * 50)
    
    tester = FoodHubAPITester()
    
    # Run all tests
    tests = [
        tester.test_health_check,
        tester.test_get_restaurants,
        tester.test_get_restaurant_by_id,
        tester.test_get_restaurant_menu,
        tester.test_search_restaurants,
        tester.test_get_cuisines,
        tester.test_filter_by_cuisine,
        tester.test_create_order,
        tester.test_get_order,
        tester.test_invalid_endpoints
    ]
    
    for test in tests:
        try:
            test()
        except Exception as e:
            print(f"❌ Test failed with exception: {str(e)}")
    
    # Print final results
    print("\n" + "=" * 50)
    print(f"📊 Final Results: {tester.tests_passed}/{tester.tests_run} tests passed")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All tests passed! Backend API is working correctly.")
        return 0
    else:
        print(f"⚠️  {tester.tests_run - tester.tests_passed} tests failed.")
        return 1

if __name__ == "__main__":
    sys.exit(main())