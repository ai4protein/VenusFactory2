"""Synthetic metadata only, independent of publisher outcomes."""
import io
import unittest
from hashlib import sha1
from types import SimpleNamespace
import xml.parsers.expat
import file_index
import safe_jats
import paired_fields as a
import second_fields as b


def sample(v=1, ident=771, heading="Proteins in titles", description="Generic words",
           terms=("solid",), reports=1, group=True, original="2024-03-01", update="2024-04-01",
           previous="2024-03-01", publication=None, license_url="https://creativecommons.org/licenses/by/4.0/"):
    record = file_index.Document(ident,v,"","")
    version = f"10.7554/eLife.{ident}.{v}"
    metadata = f'<article-id pub-id-type="publisher-id">{ident}</article-id>'
    metadata += f'<article-id pub-id-type="doi">10.7554/elife.{ident}</article-id>'
    metadata += f'<article-id specific-use="version" pub-id-type="doi">{publication or version}</article-id>'
    metadata += f'<pub-date date-type="original-publication" iso-8601-date="{original}"/>'
    if v == 2:
        metadata += f'<pub-date date-type="update" iso-8601-date="{update}"/>'
        metadata += f'<pub-history><event><date date-type="reviewed-preprint" iso-8601-date="{previous}"/></event></pub-history>'
    metadata += f'<title-group><article-title>{heading}</article-title></title-group>'
    metadata += f'<abstract><p>{description}</p></abstract>'
    metadata += '<abstract abstract-type="teaser">protein</abstract>'
    metadata += f'<permissions><license xlink:href="{license_url}" /></permissions>'
    metadata += '<kwd-group kwd-group-type="evidence-strength"><kwd>solid</kwd></kwd-group>'
    strength = '<kwd-group kwd-group-type="evidence-strength">'
    strength += "".join(f"<kwd>{t}</kwd>" for t in terms)
    strength += '</kwd-group>'
    extra = '<kwd-group kwd-group-type="claim-importance"><kwd>important</kwd></kwd-group>'
    def sub(kind,inside):
        return f'<sub-article article-type="{kind}"><front-stub>{inside}</front-stub></sub-article>'
    prefix = '<article article-type="research-article" xmlns:xlink="http://www.w3.org/1999/xlink">'
    data = prefix+'<front><article-meta>'+metadata+'</article-meta></front><body><p>protein</p></body>'
    data += sub("referee-report", strength) + sub("editor-report", (strength if group else "")+extra)*reports
    return (data+"</article>").encode("utf-8"), record


class Checks(unittest.TestCase):
    def both(self,case=None,**kwargs):
        raw,file = case or sample(**kwargs)
        x = a.read(raw,file)
        self.assertEqual(x, b.read(raw,file))
        return x

    def test_basics(self):
        first = self.both()
        second = self.both(v=2)
        self.assertFalse(first.failures())
        self.assertFalse(second.failures())
        self.assertTrue(a.dates_agree(first,second))
        self.assertEqual(len(first.indexed_title),3)
        self.assertEqual(len(second.indexed_doi),4)
        self.assertEqual(len(first.indexed_doi & second.indexed_doi),2)
        self.assertNotIn("Proteins in titles",repr(first))
        self.assertNotIn("solid",repr(first))
        self.assertEqual(first,self.both(terms=("exceptional",)))

    def test_judgement_availability(self):
        for fault,kind in [
            (dict(terms=()),"absent"),(dict(group=False),"absent"),
            (dict(terms=("unknown",)),"outside_vocabulary"),
            (dict(terms=(" SOLID ",)),"unique"),
            (dict(terms=("solid","solid")),"many_terms"),
            (dict(terms=("solid","other")),"many_terms"),
            (dict(reports=0),"no_editor"), (dict(reports=2),"many_editors")]:
            z = self.both(**fault)
            self.assertEqual(z.category, kind)
            self.assertEqual(z.checks[-1],kind=="unique")
        raw, doc=sample()
        g=b'<kwd-group kwd-group-type="evidence-strength"><kwd>solid</kwd></kwd-group>'
        self.assertEqual(self.both((raw.replace(g,g+g),doc)).category,"many_groups")

    def test_wrong_role(self):
        raw,doc=sample(group=False)
        self.assertEqual(self.both((raw,doc)).failures(),{"strength"})
        raw,doc=sample()
        self.assertTrue(self.both((raw.replace(b"evidence-strength",b"claim-importance"),doc)).failures())

    def test_wrong_version(self):
        z=self.both(publication="10.7554/elife.771.2")
        self.assertEqual(z.failures(),{"identity"})
        self.assertFalse(z.indexed_doi)
        raw,doc=sample(v=2)
        self.assertIn("identity",self.both((raw.replace(b">771<",b">772<"),doc)).failures())

    def test_date_structure(self):
        first=self.both()
        for params in [dict(update="2024-03-01"),dict(previous="2024-02-28"),
                       dict(update="2023-03-01"),dict(update="2024-02-30"),dict(update="20240415"),
                       dict(original="garbage")]:
            self.assertIn("date",self.both(v=2,**params).failures())
        second=self.both(v=2,original="2024-03-02",previous="2024-03-02")
        self.assertFalse(second.failures())
        self.assertFalse(a.dates_agree(first,second))
        self.assertFalse(a.dates_agree(first,first))

    def test_scope(self):
        for positive in ("proteins","test-PROTEIN:","soluble_proteins","Ｐｒｏｔｅｉｎ","pro<i>tein</i>"):
            self.assertTrue(self.both(heading=positive).title_topic)
        for negative in ("a label","glycoprotein","a proteinase","protein3","pseudoproteins"):
            self.assertFalse(self.both(heading=negative).broad)
        self.assertTrue(self.both(heading="control", description="A protein</p><p>b").abstract_topic)
        self.assertFalse(self.both(heading="control", description="pro</p><p>tein").broad)
        for t,u in (("","sample"),("holder","")):
            self.assertIn("text",self.both(heading=t,description=u).failures())

    def test_license_check(self):
        for url in ("http://creativecommons.org/licenses/by/3.0",
                    "https://creativecommons.org/publicdomain/zero/1.0/"):
            self.assertFalse(self.both(license_url=url).failures())
        for url in ("https://example.org/licenses/by/4.0/", "","https://creativecommons.org/licenses/by-nc/4.0/"):
            self.assertIn("license",self.both(license_url=url).failures())

    def test_merge_flow(self):
        first={1:self.both(),2:self.both(),3:self.both(),4:self.both(original="no")}
        second={1:self.both(v=2),2:self.both(v=2,terms=()),4:self.both(v=2,publication="x")}
        result,passed=a.paired(first,second,first)
        b.certify(first,second,first,result,passed)
        self.assertEqual(passed,{1})
        self.assertEqual(result["missing"],1)
        self.assertEqual(result["checks"][4]["lost"],0)
        self.assertEqual(result["checks"][4]["any"],1)
        result["checks"][4]["any"]=0
        with self.assertRaises(AssertionError):
            b.certify(first,second,first,result,passed)

    def test_group_handling(self):
        linked={4:{"c"},1:{"a"},2:{"a","b"},3:{"b"},5:set()}
        self.assertEqual(b.populations(linked), [(1,2,3),(4,),(5,)])
        self.assertEqual(b.populations({}),[])

    def test_xml_bad_input(self):
        raw, doc = sample()
        inputs = [b'<!DOCTYPE article [<!ENTITY foo "bad">]>'+raw,
                  b"<article>"*165+b"</article>"*165,
                  b"<article><front></article>"]
        for reader in (a,b):
            for source in inputs:
                with self.assertRaises((ValueError, SyntaxError, xml.parsers.expat.ExpatError)):
                    reader.read(source,doc)

    def test_sampling(self):
        samples=list(range(1,81))
        ids=file_index.schema_keys(samples)
        self.assertEqual(len(set(ids)),12)
        self.assertEqual(file_index.schema_keys(list(samples)),ids)
        self.assertEqual([sum((i-1)//20==j for i in ids) for j in range(4)],[3,3,3,3])
        for x in (samples[:10],samples[::-1],samples+[80]):
            with self.assertRaises(AssertionError):
                file_index.schema_keys(x)
        with self.assertRaises(AssertionError):
            file_index.index(b"100644 blob "+b"a"*40+b"\tpreprints/elife-preprint-1-v1.xml\n")

    def test_git_object_binding(self):
        blob=b"sample"
        ident=sha1(b"blob 6\0"+blob,usedforsecurity=False).hexdigest()
        doc=file_index.Document(1,1,"",ident)
        def stream(info,body):
            return SimpleNamespace(stdin=io.BytesIO(),stdout=io.BytesIO(ident.encode()+info+b"\n"+body+b"\n"))
        self.assertEqual(safe_jats.bytes_for(stream(b" blob 6",blob),doc),blob)
        self.assertIsNone(safe_jats.bytes_for(stream(b" missing",b""),doc))
        for item in (stream(b" blob 6",b"absent"),stream(b" blob 16777217",b""),stream(b" blob 6",b"short")):
            with self.assertRaises(AssertionError):
                safe_jats.bytes_for(item,doc)
