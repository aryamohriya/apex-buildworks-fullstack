"""Integration test; uses a temporary SQLite database, never your actual data."""
import os
import secrets
import tempfile
import unittest

temporary = tempfile.TemporaryDirectory()
os.environ.update(SECRET_KEY=secrets.token_urlsafe(48),
    DATABASE_URL="sqlite:///" + temporary.name + "/test.db",
    ADMIN_EMAIL="admin@example.com", ADMIN_PASSWORD="test-admin-password")
os.environ.pop("VERCEL", None)

from app import app, db, User, Project, Service, Enquiry

class ApexTest(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def get(self, path, expected=200):
        response = self.client.get(path)
        self.assertEqual(response.status_code, expected, path)
        return response

    def post(self, path, fields=None, expected=200):
        with self.client.session_transaction() as session:
            token = session.get("csrf_token")
        self.assertTrue(token, path)
        response = self.client.post(path, data={"csrf_token":token, **(fields or {})}, follow_redirects=True)
        self.assertEqual(response.status_code, expected, path)
        return response

    def test_full_workflow(self):
        self.assertIn(b"WE BUILD", self.get("/").data)
        self.assertIn(b"The Courtyard House", self.get("/").data)
        self.get("/project/1")
        with self.get("/static/assets/hero.webp") as response:
            self.assertEqual(response.mimetype, "image/webp")
        self.get("/admin",302)
        self.get("/my-enquiries",302)
        self.get("/register")
        self.assertEqual(self.client.post("/register",data={}).status_code,400)
        self.post("/register", dict(name="Sample Customer",email="customer@example.com",password="demo-password",confirm="demo-password"))
        self.get("/admin",403)
        response = self.post("/enquiry",dict(type="Residential construction",location="Sample city",budget="Example budget",message="A demonstration house with two floors."))
        self.assertIn(b"Demo enquiry #", response.data)
        self.assertIn(b"No response yet", response.data)
        with app.app_context():
            enquiry = Enquiry.query.one()
            self.assertEqual(enquiry.status,"New")
            eid = enquiry.id
            self.assertNotEqual(User.query.filter_by(email="customer@example.com").one().password_hash,"demo-password")
        self.post("/logout")
        self.get("/register")
        self.post("/register",dict(name="Other Person",email="other@example.com",password="other-password",confirm="other-password"))
        self.assertIn(b"No project enquiries yet",self.get("/my-enquiries").data)
        self.get(f"/admin/enquiries/{eid}",403)
        self.post("/logout")
        self.get("/admin/login")
        self.post("/admin/login",dict(email="customer@example.com",password="demo-password"))
        self.get("/admin",302)
        self.post("/admin/login",dict(email="admin@example.com",password="test-admin-password"))
        self.assertIn(b"New enquiries",self.get("/admin").data)
        self.assertIn(b"Sample Customer",self.get("/admin/customers").data)
        self.get("/admin/enquiries?status=New")
        self.get(f"/admin/enquiries/{eid}")
        self.post(f"/admin/enquiries/{eid}",dict(status="Reviewing",reply="We are reviewing your sample plan."))
        self.get("/admin/projects")
        self.get("/admin/projects/new")
        self.get("/admin/projects/1/edit")
        fields=dict(title="Sample Project",category="Commercial",subtitle="Example portfolio",description="Example concept.",stage="Planning")
        self.post("/admin/projects/new",fields)
        with app.app_context():
            pid = Project.query.filter_by(title="Sample Project").one().id
        self.post(f"/admin/projects/{pid}/edit",{**fields,"title":"Updated Project","stage":"Under construction"})
        self.assertIn(b"Updated Project", self.get("/").data)
        self.post(f"/admin/projects/{pid}/toggle")
        self.get(f"/project/{pid}",404)
        self.assertNotIn(b"Updated Project",self.get("/").data)
        self.post(f"/admin/projects/{pid}/toggle")
        self.get(f"/project/{pid}")
        self.get("/admin/services")
        self.get("/admin/services/new")
        self.get("/admin/services/1/edit")
        fields=dict(name="Renovation demo",description="Sample renovation service.",details="Planning\nFinishing")
        self.post("/admin/services/new",fields)
        with app.app_context():
            sid = Service.query.filter_by(name=fields["name"]).one().id
        self.post(f"/admin/services/{sid}/edit",{**fields,"name":"Renovation & finishing"})
        self.assertIn(b"Renovation &amp; finishing",self.get("/").data)
        self.post(f"/admin/services/{sid}/toggle")
        self.assertNotIn(b"Renovation &amp; finishing",self.get("/").data)
        self.post(f"/admin/services/{sid}/toggle")
        self.post("/logout")
        self.get("/login")
        self.post("/login",dict(email="customer@example.com",password="demo-password"))
        result=self.get("/my-enquiries")
        self.assertIn(b"We are reviewing your sample plan.",result.data)
        self.assertIn(b"Reviewing",result.data)
        self.post("/logout")
        self.get("/admin",302)

if __name__ == "__main__":
    unittest.main()
