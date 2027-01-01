from popolo.models import (
    Organization,
    Membership,
    Post,
    Area,
)
from .models import (
    Person,
)

from .news_api import NewsSearch
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.views.generic import TemplateView
from django.views.generic.list import ListView
from functools import reduce
from popolo_sources.models import LinkToPopoloSource, PopoloSource
from rest_framework import viewsets, serializers
import operator
from .timeline import (
    get_search_query,
    get_timeline,
)


FEATURED_NAMES = [
    'Mduduzi Manana',
    'Jeff Radebe',
    'Faith Muthambi',
    'Trevor Manuel',
    'Vytjie Mentor',
    'Julius Malema',
    'Lindiwe Mazibuko',
    'Pravin Gordhan',
    'Manny de Freitas',
    'Magdalene Moonsamy',
    'Cheryllyn Dudley',
    'Qedani Dorothy Mahlangu',
    'Tasneem Motara',
    'Mary-Ann Dunjwa',
    'Leigh-Ann Mathys',
]


class PersonView(TemplateView):
    template_name = "person.html"

    def get_context_data(self, **kwargs):
        context = super(TemplateView, self).get_context_data(**kwargs)
        person = get_object_or_404(Person, pk=kwargs['person_id'])
        memberships = person.memberships.order_by('end_date')

        before = self.request.GET.get('before') or None
        days = self.request.GET.get('days')
        search_query = get_search_query(person)
        results = NewsSearch.search(search_query, before=before, days=days)
        is_first_page = before is None
        is_last_page = results["next_before"] is None
        date_groups = get_timeline(results["items"], memberships, is_first_page, is_last_page)

        context['person'] = person
        context['pa_url'] = person.pa_url()
        context['date_groups'] = date_groups
        context['name_query'] = search_query
        context['news_error'] = results['error']
        context['next_url'] = (
            pagination_url(self.request, results['next_before'], results['next_days'])
            if results['next_before'] else None
        )
        # A date cursor has no compact previous-page pointer; offer the newest window.
        context['prev_url'] = (
            pagination_url(self.request, None, results['days'])
            if before else None
        )
        return context

    def render_to_response(self, context, **response_kwargs):
        response = super().render_to_response(context, **response_kwargs)
        if context.get('news_error'):
            # Do not let cache_page store a temporary news outage for 24 hours.
            response['Cache-Control'] = 'private, no-cache'
        return response


def pagination_url(request, before, days):
    params = request.GET.copy()
    params.pop('offset', None)
    params.pop('limit', None)
    params['days'] = days
    if before is None:
        params.pop('before', None)
    else:
        params['before'] = before
    querystring = params.urlencode()
    return "{}?{}".format(request.path, querystring)


class PersonSearchListView(ListView):
    """
    Display a Person List page filtered by the search query.
    """
    model = Person
    paginate_by = 20

    def get_queryset(self):
        result = super(PersonSearchListView, self).get_queryset()

        query = self.request.GET.get('q')
        if query:
            query_list = query.split()
            result = result.filter(
                reduce(operator.and_,
                       (Q(name__icontains=q) for q in query_list))
            )
        else:
            result = result.filter(name__in=FEATURED_NAMES)

        return result.order_by('name')

    def get_context_data(self, **kwargs):
        def url(obj):
            return obj.get_absolute_url()
        data = super(PersonSearchListView, self).get_context_data(**kwargs)
        object_list = data['object_list']
        object_list = [{'obj': o, 'url': url(o)} for o in object_list]
        data['object_list'] = object_list
        data['q'] = self.request.GET.get('q') or ''
        return data


# API VIEWS

class MembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = '__all__'


class MembershipViewSet(viewsets.ModelViewSet):
    queryset = Membership.objects.all()
    serializer_class = MembershipSerializer
    search_fields = (
        'label',
        'role',
        'person',
        'organization',
    )
    filterset_fields = search_fields


class PersonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Person
        fields = (
            "id",
            "start_date",
            "end_date",
            "created_at",
            "updated_at",
            "name",
            "family_name",
            "given_name",
            "additional_name",
            "honorific_prefix",
            "honorific_suffix",
            "patronymic_name",
            "sort_name",
            "email",
            "gender",
            "birth_date",
            "death_date",
            "image",
            "summary",
            "biography",
            "national_identity",
            "memberships",
        )

    memberships = MembershipSerializer(many=True, read_only=True)


class PersonViewSet(viewsets.ModelViewSet):
    queryset = Person.objects.all()
    serializer_class = PersonSerializer
    search_fields = (
        'name',
        'other_names__name',
        'family_name',
        'given_name',
        'additional_name',
        'email'
    )
    filterset_fields = search_fields


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = '__all__'


class OrganizationViewSet(viewsets.ModelViewSet):
    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer
    search_fields = (
        'name',
        'other_names__name',
        'classification',
    )
    filterset_fields = search_fields


class PostSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = '__all__'


class PostViewSet(viewsets.ModelViewSet):
    queryset = Post.objects.all()
    serializer_class = PostSerializer


class AreaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Area
        fields = '__all__'


class AreaViewSet(viewsets.ModelViewSet):
    queryset = Area.objects.all()
    serializer_class = AreaSerializer


class ContentTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentType
        fields = '__all__'


class ContentTypeViewSet(viewsets.ModelViewSet):
    queryset = ContentType.objects.all()
    serializer_class = ContentTypeSerializer


class LinkToPopoloSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = LinkToPopoloSource
        fields = '__all__'


class LinkToPopoloSourceViewSet(viewsets.ModelViewSet):
    queryset = LinkToPopoloSource.objects.all()
    serializer_class = LinkToPopoloSourceSerializer


class PopoloSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = PopoloSource
        fields = '__all__'


class PopoloSourceViewSet(viewsets.ModelViewSet):
    queryset = PopoloSource.objects.all()
    serializer_class = PopoloSourceSerializer


class AboutView(TemplateView):
    template_name = "about.html"


class ContactView(TemplateView):
    template_name = "contact.html"
